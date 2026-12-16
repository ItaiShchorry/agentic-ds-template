"""scripts/test_select.py — which tests can see this branch's change (tests/CLAUDE.md §Fast suite).

The local hooks (green, refactor, pre-push) run the tests this selects instead of the whole
suite. CI (.github/workflows/ci.yml) still runs everything; this is an inner-loop speedup,
never a gate. Stdlib only and no import of the package under test, like audit_pr.py: it must
work on a tree whose package does not even import.

Input: the changed paths — `git diff <merge-base main HEAD>..HEAD` plus the index.
Output: the test files to run, or the sentinel ALL.

The graph. Nodes are `src/<PKG>/**.py` (named by dotted module) and `tests/**.py`
(named by path). Edges are explicit import targets only:

* `from <PKG>.x.y import z` is an edge to `<PKG>.x.y`, and to `<PKG>.x.y.z`
  when that is a module. `import <PKG>.x.y` is an edge to `<PKG>.x.y`.
* Relative imports in src resolve against the importing module's package.
* A bare `from helper import x` in tests/ resolves to `helper.py` beside the importer (pytest's
  rootdir-prepend import mode puts each test directory on sys.path), else under tests/.
  Relative imports in tests/ are not resolved and force ALL.
* A string literal that is exactly a dotted <PKG> module name is an edge too — it is how
  `importlib.import_module("<PKG>.x")` reads.

The rule that makes it useful: **the implicit execution of parent packages is NOT an edge.**
Python runs `<PKG>/__init__.py` (which may import every subpackage) on every
`from <PKG>.x import y`; counting that would make every module reach every
test, and selection would always say "everything". Only a test that names the top-level
package itself (`import <PKG>`, `from <PKG> import thing`) depends on it.

Accepted blind spot: a change that breaks a module at import time also breaks every test
whose parent-package `__init__` imports it, and those are not selected; so are dependencies
the static graph cannot see (dynamic imports through computed names, data files read at
runtime, subprocesses). That is why CI keeps the full suite, and why the fallbacks below
always choose "run more".

Falls back to ALL when any of these changed: a conftest.py, pyproject.toml,
src/<PKG>/contracts/**, src/<PKG>/__init__.py, scripts/** (hooks included), a
non-Python file under src/ or tests/ (data), a non-test `.py` under tests/ (a helper, reachable
through sys.path tricks and fixtures the graph cannot see), a path this module does not
classify, or any changed src/tests file that no longer exists (a deletion takes its import
edges with it); and when a test uses a relative import, the merge-base fails or a source file
does not parse, or the change set is empty (a push from `main`). `PROJECT_FULL_SUITE=1`
forces ALL.

More rules, all in the run-more direction. tests/tooling/** is selected for plan/, docs/,
*.md, .claude/, .github/, walkthroughs/ and outside-the-project (`../.github/`) changes, because
those tests check those files. A test whose source contains a changed file's name as a string
(`root / "plan" / "CONVENTIONS.md"`) is selected. A test that rglobs a source tree
(`.rglob(`) depends on every file in it, so it is selected on any .py change. A changed
subpackage `__init__` seeds every module in that subpackage; a conftest the change reaches
selects every test in its directory subtree.

The changed paths see what is really being committed: the index is read through the hook's
GIT_INDEX_FILE, which `git commit -a` and `git commit <path>` point at a temporary index.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from project_config import FULL_SUITE_ENV, PKG
from tdd_common import run

ALL = "ALL"
SRC = "src/"
TESTS = "tests/"
TOOLING = "tests/tooling/"

_ALL_EXACT = ("pyproject.toml", f"src/{PKG}/__init__.py")
_ALL_PREFIXES = ("scripts/", f"src/{PKG}/contracts/")
_TOOLING_PREFIXES = ("plan/", "docs/", ".claude/", ".github/", "walkthroughs/")
_MODULE_NAME_RE = re.compile(re.escape(PKG) + r"(\.[A-Za-z_]\w*)+")
_REASON_SHOWN = 3


@dataclass(frozen=True)
class Selection:
    """`files` is a sorted tuple of test paths (possibly empty), or the sentinel ALL."""

    files: tuple[str, ...] | str
    reason: str


def _all(reason: str) -> Selection:
    return Selection(ALL, reason)


def _describe(paths: list[str]) -> str:
    shown = ", ".join(paths[:_REASON_SHOWN])
    more = len(paths) - _REASON_SHOWN
    return f"changed {shown}" + (f" (+{more} more)" if more > 0 else "")


def _src_module(path: str) -> str:
    """`src/<PKG>/x/y.py` -> `<PKG>.x.y`; a package `__init__` names the package."""
    parts = path[len(SRC) : -len(".py")].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


class _Graph:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.modules: set[str] = set()
        self.edges: dict[str, set[str]] = {}
        self.scanners: set[str] = set()
        self.texts: dict[str, str] = {}
        self.relative_in_tests = False
        src_files = sorted((root / SRC / PKG).rglob("*.py")) if (root / SRC / PKG).is_dir() else []
        test_files = sorted((root / TESTS).rglob("*.py")) if (root / TESTS).is_dir() else []
        for f in src_files:
            self.modules.add(_src_module(f.relative_to(root).as_posix()))
        self.test_paths = {f.relative_to(root).as_posix() for f in test_files}
        for f in [*src_files, *test_files]:
            rel = f.relative_to(root).as_posix()
            text = f.read_text(encoding="utf-8")
            tree = ast.parse(text, filename=rel)  # SyntaxError -> caller falls back to ALL
            node = _src_module(rel) if rel.startswith(SRC) else rel
            self.edges[node] = self._imports(rel, tree)
            if rel.startswith(TESTS):
                self.texts[rel] = text
                if ".rglob(" in text:
                    self.scanners.add(rel)

    def _imports(self, rel: str, tree: ast.AST) -> set[str]:
        out: set[str] = set()
        package = self._package_of(rel)
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for alias in n.names:
                    out |= self._resolve(rel, alias.name)
            elif isinstance(n, ast.ImportFrom):
                if n.level:
                    if rel.startswith(TESTS):
                        self.relative_in_tests = True  # not resolved: select() answers ALL
                    if package is None:
                        continue
                    parts = package.split(".")
                    base_parts = parts[: len(parts) - (n.level - 1)]
                    base = ".".join(base_parts + ([n.module] if n.module else []))
                else:
                    base = n.module or ""
                out |= self._resolve(rel, base)
                for alias in n.names:
                    out |= self._resolve(rel, f"{base}.{alias.name}", optional=True)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                if _MODULE_NAME_RE.fullmatch(n.value):
                    out.add(n.value)
        return out

    def _package_of(self, rel: str) -> str | None:
        if not rel.startswith(SRC):
            return None
        mod = _src_module(rel)
        return mod if rel.endswith("/__init__.py") else mod.rpartition(".")[0]

    def _resolve(self, rel: str, name: str, *, optional: bool = False) -> set[str]:
        if name == PKG or name.startswith(PKG + "."):
            # `optional` names (`from m import attr`) are kept only when they are real modules,
            # so an attribute never masquerades as one. (A deleted module never gets here:
            # select() answers ALL for any changed path that no longer exists.)
            return {name} if not optional or name in self.modules else set()
        if not rel.startswith(TESTS):
            return set()  # stdlib / third party / scripts — not part of this graph
        if "." in name:
            # `from helpers.factories import x`: tests/ is on sys.path, so a dotted name
            # is a path under tests/ (tests use absolute imports only).
            dotted = f"{TESTS}{name.replace('.', '/')}.py"
            return {dotted} if dotted in self.test_paths else set()
        beside = f"{rel.rpartition('/')[0]}/{name}.py"
        if beside in self.test_paths:
            return {beside}
        top = f"{TESTS}{name}.py"
        return {top} if top in self.test_paths else set()

    def dependents(self, changed: set[str]) -> set[str]:
        reverse: dict[str, set[str]] = {}
        for node, targets in self.edges.items():
            for t in targets:
                reverse.setdefault(t, set()).add(node)
        seen = set(changed)
        stack = list(changed)
        while stack:
            for dep in reverse.get(stack.pop(), ()):
                if dep not in seen:
                    seen.add(dep)
                    stack.append(dep)
        return seen

    def is_test(self, node: str) -> bool:
        return node in self.test_paths and Path(node).name.startswith("test_")


def _classify(path: str) -> str:
    """'all' | 'src' | 'tests' | 'tooling'."""
    name = path.rpartition("/")[2]
    if path.startswith("../"):
        return "tooling"  # outside the project (.github/ in a nested checkout): tests read it
    if name == "conftest.py" or path in _ALL_EXACT or path.startswith(_ALL_PREFIXES):
        return "all"
    if path.startswith(SRC):
        return "src" if path.startswith(f"{SRC}{PKG}/") and path.endswith(".py") else "all"
    if path.startswith(TESTS):
        if path.endswith(".md"):
            return "tooling"  # prose beside the tests; the tooling tests read it
        # A helper (any .py that is not a test file) can be reached through a sys.path
        # insertion or a conftest fixture, which the graph cannot see: ALL.
        return "tests" if path.endswith(".py") and name.startswith("test_") else "all"
    if path.startswith(_TOOLING_PREFIXES) or path.endswith(".md"):
        return "tooling"
    return "all"


def select(root: Path, changed: Iterable[str]) -> Selection:
    """The test files under `root` that can see `changed`, or ALL when that is not knowable."""
    paths = sorted(set(changed))
    if not paths:
        # merge-base == HEAD (a push from `main`): nothing to map, so run everything.
        return _all("no changes (empty change set)")
    kinds = {p: _classify(p) for p in paths}
    forcing = [p for p, k in kinds.items() if k == "all"]
    if forcing:
        return _all(_describe(forcing))
    gone = [p for p, k in kinds.items() if k in ("src", "tests") and not (root / p).exists()]
    if gone:
        # A removed file takes its import edges with it, so its importers cannot be found.
        return _all("deleted or renamed " + _describe(gone)[len("changed ") :])
    try:
        graph = _Graph(root)
    except (SyntaxError, OSError, UnicodeDecodeError, ValueError) as exc:
        return _all(f"import graph could not be built ({type(exc).__name__}: {exc})")
    if graph.relative_in_tests:
        return _all("a relative import in tests/ is not resolved")
    seeds = {_src_module(p) if k == "src" else p for p, k in kinds.items() if k != "tooling"}
    for p, k in kinds.items():
        if k == "src" and p.endswith("/__init__.py"):
            # Every module of the subpackage runs its `__init__` on import.
            pkg = _src_module(p)
            seeds |= {m for m in graph.modules if m.startswith(pkg + ".")}
    reached = graph.dependents(seeds)
    selected = {n for n in reached if graph.is_test(n)}
    for node in reached:
        if node.endswith("/conftest.py") and node in graph.test_paths:
            # A fixture reaches its tests by name, not by import.
            where = node[: -len("conftest.py")]
            selected |= {t for t in graph.test_paths if t.startswith(where) and graph.is_test(t)}
    # A test that names a changed file as a string (`root / "plan" / "CONVENTIONS.md"`)
    # reads it without importing it.
    needles = {p.rpartition("/")[2] for p in paths} - {"__init__.py"}
    selected |= {
        t for t, text in graph.texts.items() if graph.is_test(t) and any(x in text for x in needles)
    }
    if any(k in ("src", "tests") for k in kinds.values()):
        selected |= graph.scanners
    if "tooling" in kinds.values():
        selected |= {t for t in graph.test_paths if t.startswith(TOOLING) and graph.is_test(t)}
    return Selection(tuple(sorted(selected)), _describe(paths))


def _git_lines(root: Path, *args: str, keep_index: bool = False) -> list[str] | None:
    # tdd_common.run, not subprocess.run: git exports GIT_DIR (and friends) to hooks, and
    # inherited it makes git treat the cwd as the work-tree top, so `--relative` strips
    # nothing and a nested checkout's paths all arrive as `<subdir>/...` - unclassifiable,
    # which silently turned every hook run into ALL.
    r = run(["git", *args], cwd=root, check=False, keep_index=keep_index)
    if r.returncode != 0:
        return None
    return [line for line in r.stdout.splitlines() if line]


def changed_paths(root: Path, base: str = "main") -> list[str] | None:
    """Committed since the merge-base with `base`, plus staged; None if that cannot be told."""
    mb = _git_lines(root, "merge-base", base, "HEAD")
    if not mb:
        return None
    prefix_lines = _git_lines(root, "rev-parse", "--show-prefix")
    if prefix_lines is None:
        return None
    prefix = prefix_lines[0] if prefix_lines else ""
    # Not `--relative`: it silently drops what lies outside the project dir (a nested
    # checkout's `../.github/`). Paths come toplevel-relative; strip the project prefix and
    # spell anything outside it `../...`.
    flags = ("--name-only", "--no-renames")
    committed = _git_lines(root, "diff", *flags, f"{mb[0]}..HEAD")
    # keep_index: under `git commit -a` / `git commit <path>` the temporary index named by
    # GIT_INDEX_FILE is the only place the commit's content is visible.
    staged = _git_lines(root, "diff", "--cached", *flags, keep_index=True)
    if committed is None or staged is None:
        return None
    both = committed + staged
    return sorted({p[len(prefix) :] if p.startswith(prefix) else f"../{p}" for p in both})


def selection_for(
    root: Path, base: str = "main", env: Mapping[str, str] | None = None
) -> Selection:
    """What a hook runs: the override, else the selection for this branch's changes."""
    env = os.environ if env is None else env
    if env.get(FULL_SUITE_ENV) == "1":
        return _all(f"{FULL_SUITE_ENV}=1")
    changed = changed_paths(root, base)
    if changed is None:
        return _all(f"merge-base with {base} failed")
    return select(root, changed)


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parent.parent
    sel = selection_for(root, base=argv[0] if argv else "main")
    if sel.files == ALL:
        print(f"ALL; reason: {sel.reason}")
    else:
        print(f"{len(sel.files)} file(s); reason: {sel.reason}")
        print("\n".join(sel.files))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
