"""scripts/test_cache.py — skip hook tests whose inputs did not change.

A test file that passed `STREAK_MIN` times against the same fingerprint (its import closure,
its conftests, the files its text names, pyproject, the interpreter) is not re-run by a local
hook, except for a seeded, age-weighted sample. A failure with unchanged inputs goes to a
flaky ledger. The store lives in the git common dir, so every worktree shares it. Only hook
runs read it: LOCAL-CI and CI run everything.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import sysconfig
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from project_config import NO_TEST_CACHE_ENV
from tdd_common import run
from test_select import PKG, SRC, TESTS, TOOLING, _classify, _Graph

STREAK_MIN = 1  # the commit -> push repeat must skip; the seeded sample covers drift
SAMPLE_MIN = 5
FLAKY_DAYS = 14
NO_CACHE_ENV = NO_TEST_CACHE_ENV
_LOCKFILES = ("uv.lock", "requirements*.txt")
_PLAIN = {"__init__.py", "conftest.py"}
# The one marker pair the hooks use: a pre-commit pass under NARROW plus a pass of the slow tests
# alone is a pass under WIDE (the pre-push marker).
WIDE = "not integration"
NARROW = "not integration and not slow"
COMPLEMENT = "(not integration) and slow"


def complement_of(wide: str, narrow: str) -> str | None:
    """The `-m` expression that runs what `wide` selects and `narrow` does not; None if unknown."""
    return COMPLEMENT if (wide, narrow) == (WIDE, NARROW) else None


def build_graph(root: Path) -> _Graph | None:
    try:
        return _Graph(root)
    except (SyntaxError, OSError, UnicodeDecodeError, ValueError):
        return None


def all_tests(root: Path) -> list[str]:
    found = (root / TESTS).rglob("test_*.py") if (root / TESTS).is_dir() else ()
    return sorted(p.relative_to(root).as_posix() for p in found)


# --- fingerprints -----------------------------------------------------------------------------


def _git_out(root: Path, *args: str) -> str:
    r = run(["git", *args], cwd=root, check=False, keep_index=True)
    return r.stdout if r.returncode == 0 else ""


def _dist_names() -> list[str]:
    """Installed distributions of this interpreter: a venv upgrade changes the fingerprint."""
    site = Path(sysconfig.get_paths()["purelib"])
    return sorted(p.name for p in site.glob("*.dist-info")) if site.is_dir() else []


class _Hasher:
    def __init__(self, root: Path, graph: _Graph | None) -> None:
        self.root, self.graph = root, graph
        top = _git_out(root, "rev-parse", "--show-toplevel").strip()
        self.top = Path(top) if top else root
        self.memo: dict[str, str] = {}
        self.tracked = [x for x in _git_out(root, "ls-files").splitlines() if x]
        names = {x.rpartition("/")[2] for x in self.tracked} - _PLAIN
        self.names = sorted(names)
        # What test_select answers ALL for (conftests, helpers, data, prompts, contracts, scripts,
        # pyproject): the import graph cannot see how they reach a test, so every test hashes them.
        everywhere = [x for x in self.tracked if _classify(x) == "all"]
        self.base = self._combine(
            [
                sys.version,
                *_dist_names(),
                *(self.file(p.name) for p in self._project_files()),
                *(f"{x}={self.file(x)}" for x in everywhere),
            ]
        )
        self.tree: str | None = None

    def _project_files(self) -> list[Path]:
        found = [self.root / "pyproject.toml"]
        for pattern in _LOCKFILES:
            found += sorted(self.root.glob(pattern))
        return found

    @staticmethod
    def _combine(parts: Iterable[str]) -> str:
        return hashlib.sha256("\0".join(parts).encode()).hexdigest()

    def _hash(self, path: Path) -> str:
        key = str(path)
        if key not in self.memo:
            try:
                self.memo[key] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                self.memo[key] = "-"
        return self.memo[key]

    def file(self, rel: str) -> str:
        return self._hash(self.root / rel)

    def whole_tree(self) -> str:
        """Every tracked file of the repo (its top level, not the project dir) and its edits."""
        if self.tree is None:
            modified = [x for x in _git_out(self.top, "ls-files", "-m").splitlines() if x]
            parts = [
                _git_out(self.top, "ls-files", "-s"),
                *(self._hash(self.top / m) for m in modified),
            ]
            self.tree = self._combine(parts)
        return self.tree

    def inputs(self, test: str) -> set[str]:
        graph = self.graph
        assert graph is not None
        where = test.split("/")
        conftests = ["/".join(where[:i]) + "/conftest.py" for i in range(1, len(where))]
        # The closure starts at the conftests too: pytest imports them before the test.
        starts = [test, *(c for c in conftests if c in graph.edges)]
        nodes, stack = set(starts), list(starts)
        while stack:
            for t in graph.edges.get(stack.pop(), ()):
                if t not in nodes:
                    nodes.add(t)
                    stack.append(t)
        files = {test}
        for n in nodes:
            if n != PKG and not n.startswith(PKG + "."):
                files.add(n)
                continue
            parts = n.split(".")
            base = SRC + "/".join(parts)
            files |= {f"{base}.py", f"{base}/__init__.py"}
            files |= {SRC + "/".join(parts[:i]) + "/__init__.py" for i in range(1, len(parts))}
        files |= set(conftests)
        text = graph.texts.get(test, "")
        named = {n for n in self.names if n in text}
        files |= {x for x in self.tracked if x.rpartition("/")[2] in named}
        return {f for f in files if (self.root / f).is_file()}

    def fingerprint(self, test: str) -> str:
        graph = self.graph
        if graph is None or test.startswith(TOOLING) or test in graph.scanners:
            return self._combine([self.base, self.whole_tree()])
        pairs = [f"{f}={self.file(f)}" for f in sorted(self.inputs(test))]
        return self._combine([self.base, *pairs])


def fingerprints(root: Path, files: Iterable[str], graph: _Graph | None) -> dict[str, str]:
    hasher = _Hasher(root, graph)
    return {f: hasher.fingerprint(f) for f in files}


def fingerprint(root: Path, test_file: str, graph: _Graph | None) -> str:
    return fingerprints(root, [test_file], graph)[test_file]


# --- the store --------------------------------------------------------------------------------


def satisfies(stored: str, wanted: str) -> bool:
    """A pass under `stored` counts for a run under `wanted`: the same marker, or a superset run."""
    return stored == wanted or (
        stored == "not integration" and wanted == "not integration and not slow"
    )


def store_dir(root: Path) -> Path | None:
    r = run(["git", "rev-parse", "--git-common-dir"], cwd=root, check=False)
    out = r.stdout.strip()
    if r.returncode != 0 or not out:
        return None
    return (root / out).resolve() / f"{PKG}-test-cache"


def load_passes(store: Path) -> dict[str, dict[str, object]]:
    try:
        data = json.loads((store / "passes.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def merge_passes(
    store: Path, updates: dict[str, dict[str, object]], deletes: Iterable[str]
) -> None:
    """Read, merge, atomic replace. A concurrent writer can lose a record, never corrupt it."""
    data = load_passes(store)
    for gone in deletes:
        data.pop(gone, None)
    data.update(updates)
    store.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=store, suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    try:
        os.replace(tmp, store / "passes.json")
    except (
        OSError
    ):  # a concurrent replace (Windows): this record is lost, which only costs a re-run
        Path(tmp).unlink(missing_ok=True)


def recent_flaky(store: Path, now: float) -> set[str]:
    try:
        lines = (store / "flaky.jsonl").read_text().splitlines()
    except OSError:
        return set()
    out: set[str] = set()
    for line in lines:
        try:
            entry = json.loads(line)
            if now - float(entry["ts"]) <= FLAKY_DAYS * 86400:
                out.add(entry["file"])
        except (ValueError, KeyError, TypeError):
            continue
    return out


def _outcomes(junit: Path, files: Iterable[str]) -> dict[str, bool]:
    """file -> passed, for every file with at least one testcase in the junit XML."""
    mods = sorted(((f[: -len(".py")].replace("/", "."), f) for f in files), reverse=True)
    result: dict[str, bool] = {}
    try:
        cases = ET.parse(junit).getroot().iter("testcase")
    except (OSError, ET.ParseError):
        return result
    for case in cases:
        ident = case.get("classname") or case.get("name") or ""
        owner = next((f for m, f in mods if ident == m or ident.startswith(m + ".")), None)
        if owner is None:
            continue
        bad = case.find("failure") is not None or case.find("error") is not None
        result[owner] = result.get(owner, True) and not bad
    return result


@dataclass(frozen=True)
class Rec:
    fingerprint: str
    marker: str
    streak: int
    last_run: float


def parse_rec(raw: object) -> Rec | None:
    """A well-formed stored record, else None: a malformed one counts as not cached."""
    if not isinstance(raw, dict):
        return None
    try:
        return Rec(
            str(raw["fingerprint"]),
            str(raw["marker"]),
            int(str(raw["streak"])),
            float(str(raw["last_run"])),
        )
    except (KeyError, ValueError, TypeError):
        return None


def record(
    store: Path,
    junit: Path,
    fps: dict[str, str],
    marker: str,
    ctx: dict[str, object],
    assume_pass: Iterable[str] = (),
) -> None:
    """Fold one run's per-file outcomes into the store; ledger a failure with inputs unchanged.

    `assume_pass` names files that ran and collected nothing: they pass unless the junit says not.
    """
    now = time.time()
    old = load_passes(store)
    updates: dict[str, dict[str, object]] = {}
    deletes: list[str] = []
    outcomes = {f: True for f in assume_pass if f in fps} | _outcomes(junit, fps)
    for file, passed in outcomes.items():
        prev = parse_rec(old.get(file))
        same = prev is not None and prev.fingerprint == fps[file]
        if passed:
            # A weaker-marker run under a stored superset marker leaves the record's marker alone.
            keep = prev is not None and same and satisfies(prev.marker, marker)
            updates[file] = {
                "fingerprint": fps[file],
                "marker": prev.marker if prev is not None and keep else marker,
                "streak": prev.streak + 1 if prev is not None and keep else 1,
                "last_run": now,
            }
            continue
        deletes.append(file)
        if prev is not None and same and satisfies(prev.marker, marker):
            entry = {"ts": now, "file": file, "fingerprint": fps[file], **ctx}
            store.mkdir(parents=True, exist_ok=True)
            with (store / "flaky.jsonl").open("a") as fh:
                fh.write(json.dumps(entry) + "\n")
            print(
                f"FLAKY? {file}: failed with inputs unchanged since a pass (streak {prev.streak})"
            )
    merge_passes(store, updates, deletes)


def choose(
    store: Path, files: list[str], fps: dict[str, str], marker: str, seed: int
) -> tuple[list[str], int, int, list[str]]:
    """(files to run in full, eligible count, sampled count, files owing the complement run only).

    Uncached files always run. A file passed under the narrow marker owes only the complement run
    when the wanted marker is the wide one (`complement_of`); a sampled file runs in full.
    """
    now = time.time()
    passes, flaky = load_passes(store), recent_flaky(store, now)
    cached: list[str] = []
    partial: list[str] = []
    last_run: dict[str, float] = {}
    for f in files:
        rec = parse_rec(passes.get(f))
        if rec is None or rec.fingerprint != fps[f] or rec.streak < STREAK_MIN or f in flaky:
            continue
        last_run[f] = rec.last_run
        if satisfies(rec.marker, marker):
            cached.append(f)
        elif complement_of(marker, rec.marker) is not None:
            partial.append(f)
    eligible = [*cached, *partial]
    k = min(len(eligible), max(SAMPLE_MIN, -(-len(eligible) // 10)))
    rng = random.Random(seed)

    def key(f: str) -> float:  # weighted sampling without replacement (Efraimidis-Spirakis)
        age = max(0.0, now - last_run[f]) / 86400
        return float(rng.random() ** (1.0 / (1.0 + age)))

    keyed = sorted(eligible, key=key, reverse=True)
    sampled = set(keyed[:k])
    skipped = set(eligible)
    run = [f for f in files if f in sampled or f not in skipped]
    return run, len(eligible), k, [f for f in files if f in partial and f not in sampled]
