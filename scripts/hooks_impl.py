"""scripts/hooks_impl.py — git hook implementations (plan/RULES.md #6)."""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

import test_cache
from project_config import PKG
from suite_lock import hold
from tdd_common import (
    PREFIX_RE,
    REMINDER,
    current_branch,
    docs_path_allowed,
    expected_tag,
    print_handoff,
    read_phase,
    root_dir,
    run,
    showcase_path_allowed,
    spike_path_allowed,
    staged_files,
    state_file,
)
from test_select import ALL, FULL_SUITE_ENV, Selection, selection_for

ASSERT_RE = re.compile(r"^\s*assert\b")
SUMMARY_RE = re.compile(r"(\d+) (?:passed|failed|errors?|skipped|xfailed|xpassed)\b")
# pytest exit 5 is "collected nothing": every selected file may be `slow`, which the
# pre-commit marker deselects. That is an empty run, not a failure.
PYTEST_OK = (0, 5)
# Exit codes whose junit tells the truth per file: 0 passed, 1 some failed. 2 is an interrupt,
# so a partial junit would mark files that never finished as passed.
RECORDED = (0, 1)
# RAM the suite lock must see free before a run starts: a run over a file list needs less than
# the whole suite.
# The pytest argv of the two hook runs the test cache reconciles (`test_cache.complement_of`):
# the pre-commit runs (green, refactor) skip `slow`, the pre-push run does not.
REFACTOR_ARGV = [sys.executable, "-m", "pytest", "-m", "not integration and not slow", "-q", "-x"]
PUSH_ARGV = [sys.executable, "-m", "pytest", "-m", "not integration", "-n", "4", "-q"]
FULL_RUN_MIN_FREE_GB = 6.0
SELECTED_RUN_MIN_FREE_GB = 3.5


def fail(msg: str) -> int:
    print(msg, file=sys.stderr)
    return 1


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


@contextmanager
def _held(root: Path, min_free_gb: float) -> Iterator[None]:
    """The suite lock, in the real project only (a hold nests: the inner one is a no-op)."""
    if (root / "src" / PKG).is_dir():
        with hold(worktree=str(root), min_free_gb=min_free_gb):
            yield
    else:
        yield


def _run_pytest(
    root: Path, argv: list[str], min_free_gb: float = FULL_RUN_MIN_FREE_GB
) -> subprocess.CompletedProcess[str]:
    """Every hook pytest run, queued behind the per-user suite lock (scripts/suite_lock.py).

    Only in the real project: a scratch fixture (no `src/<PKG>`, the same gate as
    `_check_interpreter`) is a tooling test's own sandbox and must neither queue behind nor
    hold up the real suites on the machine.
    """
    with _held(root, min_free_gb):
        return run(argv, cwd=root, check=False)


def _marker(argv: list[str]) -> str:
    """The pytest `-m` expression (the one after `python -m pytest`)."""
    args = argv[argv.index("pytest") + 1 :] if "pytest" in argv else argv
    return args[args.index("-m") + 1] if "-m" in args else ""


def _branch_name(root: Path) -> str:
    """The current branch for a ledger line; a repo with no commits has none."""
    out = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, check=False).stdout.strip()
    return out or "unknown"


def _with_marker(argv: list[str], marker: str) -> list[str]:
    """`argv` with its pytest `-m` expression replaced (not the `-m` of `python -m pytest`)."""
    start = argv.index("pytest") + 1 if "pytest" in argv else 0
    out = list(argv)
    out[start + argv[start:].index("-m") + 1] = marker
    return out


def _fold(
    root: Path,
    store: Path,
    ctx: dict[str, object],
    junit: Path,
    fps: dict[str, str],
    marker: str,
    graph: bool,
    assume: Sequence[str] = (),
) -> None:
    """Record one finished run. A file whose inputs changed while pytest ran gets no pass."""
    now = test_cache.fingerprints(root, list(fps), test_cache.build_graph(root) if graph else None)
    stable = {f: v for f, v in fps.items() if now.get(f) == v}
    try:
        test_cache.record(store, junit, stable, marker, ctx, [f for f in assume if f in stable])
        test_cache.merge_passes(store, {}, [f for f in fps if f not in stable])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"{ctx['hook']}: test cache not updated ({type(exc).__name__}: {exc})")


def _recorded_run(
    root: Path,
    hook: str,
    argv: list[str],
    files: list[str],
    floor: float,
    fps: dict[str, str] | None = None,
    seed: int | None = None,
    partial: Sequence[str] = (),
    graph: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run `argv` over `files` and fold the per-file outcomes into the test cache.

    `partial` files already passed under the narrow marker: only their slow tests run, under the
    complement marker, in the same suite-lock hold. A pass there records them under `argv`'s marker.
    """
    store = test_cache.store_dir(root)
    if store is None or not (files or partial):
        return _run_pytest(root, [*argv, *files], floor)
    seed = time.time_ns() if seed is None else seed
    marker = _marker(argv)
    if fps is None:
        built = test_cache.build_graph(root) if graph else None
        fps = test_cache.fingerprints(root, [*files, *partial], built)
    ctx: dict[str, object] = {"hook": hook, "branch": _branch_name(root), "seed": seed}
    result: subprocess.CompletedProcess[str] | None = None
    with tempfile.TemporaryDirectory() as tmp, _held(root, floor):
        if files:
            junit = Path(tmp) / "junit.xml"
            result = _run_pytest(root, [*argv, f"--junitxml={junit}", *files], floor)
            if result.returncode in RECORDED:
                _fold(root, store, ctx, junit, {f: fps[f] for f in files}, marker, graph)
        if partial and (result is None or result.returncode in PYTEST_OK):
            junit = Path(tmp) / "complement.xml"
            expr = test_cache.complement_of(marker, test_cache.NARROW)
            assert expr is not None
            second = _run_pytest(
                root, [*_with_marker(argv, expr), f"--junitxml={junit}", *partial], floor
            )
            if second.returncode in RECORDED + (5,):
                nothing = partial if second.returncode in PYTEST_OK else ()
                part = {f: fps[f] for f in partial}
                _fold(root, store, ctx, junit, part, marker, graph, nothing)
            if result is None or second.returncode not in PYTEST_OK:
                result = second
    assert result is not None
    return result


def _run_selection(
    root: Path,
    hook: str,
    argv: list[str],
    selection: Selection,
    already_ran: list[str],
    *,
    seed: int | None = None,
) -> subprocess.CompletedProcess[str] | None:
    """Run `argv` over the selected test files (scripts/test_select.py); None if none ran.

    Local hooks run only the tests a change can reach, and skip those that passed
    `test_cache.STREAK_MIN` times on identical inputs, bar a seeded sample (scripts/test_cache.py).
    CI runs everything. Outside a git repo there is no cache and `argv` runs as it always did.
    """
    is_all = selection.files == ALL
    store = test_cache.store_dir(root)
    if store is None:
        if is_all:
            result = _run_pytest(root, argv)
            print(f"{hook}: full suite; reason: {selection.reason}")
            return result
        plain = [f for f in selection.files if f not in already_ran]
        if not plain:
            print(f"{hook}: selected no tests; reason: {selection.reason}")
            return None
        result = _run_pytest(root, [*argv, *plain], SELECTED_RUN_MIN_FREE_GB)
        tests = sum(int(n) for n in SUMMARY_RE.findall(result.stdout))
        print(
            f"{hook}: selected {_plural(tests, 'test')} in {_plural(len(plain), 'file')}; "
            f"reason: {selection.reason}"
        )
        return result
    files = (
        test_cache.all_tests(root)
        if is_all
        else [f for f in selection.files if f not in already_ran]
    )
    if not files:
        print(f"{hook}: selected no tests; reason: {selection.reason}")
        return None
    seed = time.time_ns() if seed is None else seed
    graph = None if is_all else test_cache.build_graph(root)
    fps = test_cache.fingerprints(root, files, graph)
    bypass = FULL_SUITE_ENV in os.environ and os.environ[FULL_SUITE_ENV] == "1"
    bypass = bypass or os.environ.get(test_cache.NO_CACHE_ENV) == "1"
    todo, cached, sampled, partial = (
        (files, 0, 0, []) if bypass else test_cache.choose(store, files, fps, _marker(argv), seed)
    )
    extra = f", {len(partial)} complement" if partial else ""
    print(
        f"{hook}: ran {len(todo)} of {len(files)} files ({cached} cached, {sampled} sampled"
        f"{extra}; seed {seed}); reason: {selection.reason}"
    )
    if not todo and not partial:
        return None
    small = not is_all and len(todo) * 2 < len(test_cache.all_tests(root))
    floor = SELECTED_RUN_MIN_FREE_GB if small else FULL_RUN_MIN_FREE_GB
    return _recorded_run(root, hook, argv, todo, floor, fps, seed, partial, graph is not None)


def _check_interpreter(root: Path, hook: str) -> int:
    """The imported package must be THIS tree's (scripts/hooks/_python.sh binds it).

    Not a second, independent guard: with `scripts/hooks/_python.sh` binding `$ROOT/src` this
    passes almost always. It is the *receipt* that the binding took effect — an exported
    variable is exactly the kind of mechanism that fails without saying so, and the failure
    mode of a silent mechanism must not itself be silent.
    """
    pkg = root / "src" / PKG
    if not pkg.is_dir():
        # A scratch fixture, not the real project: a tooling test's scratch repo has no
        # `src/<PKG>`, so every scratch repo mismatches by construction. The gate is a path on
        # disk rather than an env var deliberately — a fixture that must opt out of a
        # correctness check will forget to, and an env var would also be settable by the
        # very worktree the check protects.
        return 0
    # find_spec, not `import <PKG>`: same resolution, none of the package's import
    # cost, and this runs on every commit.
    spec = importlib.util.find_spec(PKG)
    origin = None if spec is None or spec.origin is None else Path(spec.origin).resolve().parent
    required = pkg.resolve()
    if origin == required:
        return 0
    actual = f"nothing ({PKG} is not importable)" if origin is None else str(origin)
    return fail(
        f"{hook}: interpreter resolves {PKG} to {actual}, required {required} "
        "(this worktree). Remedy: unset PYTHONPATH and re-run, or reinstall with "
        '`python -m pip install -e ".[dev]"` from this worktree.'
    )


def _check_red(root: Path, files: list[str]) -> int:
    bad = [f for f in files if not f.startswith("tests/")]
    if bad:
        return fail(
            f"pre-commit(red): staged path(s) outside tests/**: {bad}. "
            "Remedy: unstage them or switch phase with `scripts/tdd <phase>`."
        )
    py_tests = [f for f in files if f.endswith(".py")]
    if py_tests:
        result = _run_pytest(
            root,
            [sys.executable, "-m", "pytest", "-q", "--tb=no", *py_tests],
            SELECTED_RUN_MIN_FREE_GB,
        )
        if result.returncode in (0, 5):
            reason = "passed" if result.returncode == 0 else "collected no tests"
            return fail(
                f"pre-commit(red): staged tests {reason} (exit {result.returncode}); "
                "a red commit must FAIL. Remedy: write a failing assertion first."
            )
    return 0


def _check_green(root: Path, files: list[str]) -> int:
    # test_*.py, not every .py under tests/: helpers live there too (conftest.py,
    # scratch_git.py), pytest collects nothing from them and exits 5, and this step read
    # that as "the staged tests did not pass" — so a helper could never be committed in
    # green at all. The full-suite run below still covers them.
    py_tests = [f for f in files if f.startswith("tests/") and Path(f).name.startswith("test_")]
    if py_tests:
        result = _recorded_run(
            root,
            "pre-commit(green)",
            [sys.executable, "-m", "pytest", "-m", "not integration", "-q", "--tb=no"],
            py_tests,
            SELECTED_RUN_MIN_FREE_GB,
        )
        if result.returncode != 0:
            # The subprocess output is the only record of *why*. Locally you can rerun
            # pytest and look; in CI this is the sole copy, and without it an exit code
            # alone is unfalsifiable — "staged tests did not pass" on a body of
            # `assert 1 == 1` says nothing about what actually happened.
            return fail(
                f"pre-commit(green): staged tests did not pass (exit {result.returncode}). "
                "Remedy: fix src/ until the staged tests pass.\n"
                f"--- pytest stdout ---\n{result.stdout}"
                f"--- pytest stderr ---\n{result.stderr}"
            )
    # `slow` is excluded HERE and in _check_refactor ONLY — the two runs that fire many
    # times per PR. pre_push and CI keep running everything, so nothing stops being gated
    # before a merge; what this removes is repeated cost, not coverage.
    # Only the tests the change can reach run here (scripts/test_select.py); CI runs all.
    fast = _run_selection(
        root,
        "pre-commit(green)",
        REFACTOR_ARGV,
        selection_for(root),
        py_tests,
    )
    if fast is not None and fast.returncode not in PYTEST_OK:
        return fail(
            f"pre-commit(green): selected suite failed (exit {fast.returncode}). "
            "Remedy: fix the regression before committing.\n"
            f"{fast.stdout}"
        )
    return 0


def _check_refactor(root: Path, files: list[str]) -> int:
    fast = _run_selection(
        root,
        "pre-commit(refactor)",
        REFACTOR_ARGV,
        selection_for(root),
        [],
    )
    if fast is not None and fast.returncode not in PYTEST_OK:
        return fail(
            f"pre-commit(refactor): selected suite failed (exit {fast.returncode}). "
            "Remedy: refactor commits must keep the suite green.\n"
            f"{fast.stdout}"
        )
    test_files = [f for f in files if f.startswith("tests/")]
    # Added asserts are allowed only in a tests-only commit: with src/ staged beside them they
    # would be new behavior whose test never ran red.
    tests_only = len(test_files) == len(files)
    if test_files:
        diff = run(
            ["git", "diff", "--cached", "-U0", "--", *test_files], cwd=root, check=False
        ).stdout
        bad_lines = [
            line
            for line in diff.splitlines()
            # In a tests-only commit, removed lines only: an ADDED assert tightens a test of
            # correct code, and the selected suite above already proved it passes. A changed
            # assert is a removal plus an addition, so it is still caught.
            if (line.startswith("-") or (line.startswith("+") and not tests_only))
            and not line.startswith(("---", "+++"))
            and ASSERT_RE.search(line[1:])
        ]
        if bad_lines:
            return fail(
                f"pre-commit(refactor): assert line(s) changed or removed in tests/: "
                f"{bad_lines}. Remedy: refactor commits may add assertions only in a "
                "tests-only commit, and never change or remove one."
            )
    return 0


def _check_docs(root: Path, files: list[str]) -> int:
    bad = [f for f in files if not docs_path_allowed(f)]
    if bad:
        return fail(
            f"pre-commit(docs): staged path(s) outside docs scope: {bad}. "
            "Remedy: docs commits may only touch *.md, docs/**, plan/**."
        )
    return 0


def _check_showcase(root: Path, files: list[str]) -> int:
    # Deliberately runs no pytest: walkthroughs are consumer code.
    bad = [f for f in files if not showcase_path_allowed(f)]
    if bad:
        return fail(
            f"pre-commit(showcase): staged path(s) outside showcase scope: {bad}. "
            "Remedy: showcase commits may only touch walkthroughs/**, docs/capabilities.md, "
            "docs/status.md, docs/memory/**, plan/ROADMAP.md, plan/value/**, "
            ".claude/skills/showcase/**."
        )
    return 0


def _check_spike(root: Path, files: list[str]) -> int:
    # Deliberately runs no pytest: a spike is a scratch experiment on the research track
    # (docs/agents/ORCHESTRATOR.md §Two tracks), never library code or tests.
    bad = [f for f in files if not spike_path_allowed(f)]
    if bad:
        return fail(
            f"pre-commit(spike): staged path(s) outside spike scope: {bad}. "
            "Remedy: spike commits may only touch tmp/** and docs/bench/spikes/**; a finding "
            "row or a task file is a separate docs commit on a plan/ branch."
        )
    return 0


def pre_commit(argv: list[str]) -> int:
    root = root_dir()
    rc = _check_interpreter(root, "pre-commit")
    if rc != 0:
        return rc
    branch = current_branch(root)
    phase = read_phase(root, branch)
    if phase is None:
        return fail(
            "pre-commit: no TDD phase set for this branch. "
            "Remedy: run `scripts/tdd <red|green|refactor|docs|showcase|spike>` first."
        )
    handlers = {
        "red": _check_red,
        "green": _check_green,
        "refactor": _check_refactor,
        "docs": _check_docs,
        "showcase": _check_showcase,
        "spike": _check_spike,
    }
    handler = handlers.get(phase)
    if handler is None:
        return fail(f"pre-commit: unknown phase '{phase}'.")
    files = staged_files(root)
    t0 = time.monotonic()
    rc = handler(root, files)
    print(f"pre-commit({phase}): {time.monotonic() - t0:.1f}s elapsed")
    return rc


def commit_msg(argv: list[str]) -> int:
    if not argv:
        return fail("commit-msg: missing message file path.")
    text = Path(argv[0]).read_text()
    first_line = text.splitlines()[0] if text.strip() else ""
    root = root_dir()
    branch = current_branch(root)
    phase = read_phase(root, branch)
    if phase is None:
        return fail(
            "commit-msg: no TDD phase set for this branch. "
            "Remedy: run `scripts/tdd <red|green|refactor|docs|showcase|spike>` first."
        )
    tag = expected_tag(branch)
    if tag is None:
        return fail(
            f"commit-msg: branch '{branch}' matches no tagged shape; expected 'pr-NN-slug' "
            "(-> PR-NN), 'plan/<slug>' (-> PLAN, a plan-expansion PR owning no task number), "
            "'spike/<id>' (-> SPIKE, a research-track report) "
            "or 'contract-change/<topic>' (-> CC). "
            "Remedy: `scripts/new_pr.sh NN slug`, or rename with `git branch -m <shape>`."
        )
    expected = f"{phase}({tag}): "
    if not first_line.startswith(expected):
        return fail(
            f"commit-msg: message must start with '{expected}' (got '{first_line}'). "
            "Remedy: rewrite the message with the correct phase/PR prefix."
        )
    return 0


def library_suite_needed(root: Path, base: str = "main") -> bool:
    """False iff the branch's diff against `base` is non-empty and entirely showcase-scoped
    or entirely spike-scoped (neither can break the library).

    A stale or missing `base` can only enlarge the diff (or fail the merge-base), so the
    failure direction is "the suite runs anyway".
    """
    mb = run(["git", "merge-base", base, "HEAD"], cwd=root, check=False)
    if mb.returncode != 0:
        return True
    out = run(
        ["git", "diff", "--name-only", "--no-renames", "--relative", f"{mb.stdout.strip()}..HEAD"],
        cwd=root,
        check=False,
    ).stdout
    files = [line for line in out.splitlines() if line]
    if not files:
        return True
    return not (
        all(showcase_path_allowed(f) for f in files) or all(spike_path_allowed(f) for f in files)
    )


def head_phase(root: Path) -> str | None:
    """The TDD phase of HEAD's subject (`red(PR-12): ...` -> "red"), or None."""
    subject = run(["git", "log", "-1", "--format=%s"], cwd=root, check=False).stdout.strip()
    m = PREFIX_RE.match(subject)
    return m.group(1) if m else None


def pre_push(argv: list[str]) -> int:
    root = root_dir()
    rc = _check_interpreter(root, "pre-push")
    if rc != 0:
        return rc
    t0 = time.monotonic()
    if head_phase(root) == "red":
        # A red head fails its tests by design: the draft `QUESTION:` PR path (CLAUDE.md
        # golden rule 1). Merges are still gated on the full suite (CI or local CI).
        print("pre-push: head is a red commit; test suite skipped, mypy and ruff still run")
        mypy = run([sys.executable, "-m", "mypy", "--strict", "src/"], cwd=root, check=False)
        if mypy.returncode != 0:
            return fail(f"pre-push: mypy --strict failed:\n{mypy.stdout}")
    elif library_suite_needed(root):
        fast = _run_selection(
            root,
            "pre-push",
            # xdist on the pre-push run only: the pre-commit runs are interpreter-start
            # bound and every worker pays it again. Capped at 4, not auto: behind the suite
            # lock 4 workers measured as fast as 20, and 4 cannot thrash a shared machine.
            PUSH_ARGV,
            selection_for(root),
            [],
        )
        if fast is not None and fast.returncode not in PYTEST_OK:
            return fail(f"pre-push: selected suite failed (exit {fast.returncode}).\n{fast.stdout}")
        mypy = run([sys.executable, "-m", "mypy", "--strict", "src/"], cwd=root, check=False)
        if mypy.returncode != 0:
            return fail(f"pre-push: mypy --strict failed:\n{mypy.stdout}")
    else:
        print("pre-push: showcase- or spike-only diff; library suite and mypy skipped")
    ruff_check = run([sys.executable, "-m", "ruff", "check", "."], cwd=root, check=False)
    if ruff_check.returncode != 0:
        return fail(f"pre-push: ruff check failed:\n{ruff_check.stdout}")
    ruff_fmt = run([sys.executable, "-m", "ruff", "format", "--check", "."], cwd=root, check=False)
    if ruff_fmt.returncode != 0:
        return fail(f"pre-push: ruff format --check failed:\n{ruff_fmt.stdout}")
    print(f"pre-push: OK ({time.monotonic() - t0:.1f}s elapsed)")
    return 0


def post_checkout(argv: list[str]) -> int:
    flag = argv[2] if len(argv) > 2 else "0"
    if flag != "1":
        return 0
    root = root_dir()
    branch = current_branch(root)
    if state_file(root, branch).exists():
        return 0
    print(REMINDER)
    print_handoff(root, branch)
    return 0


def main(argv: list[str]) -> int:
    if not argv:
        print(
            "usage: hooks_impl.py <pre-commit|commit-msg|pre-push|post-checkout> [...]",
            file=sys.stderr,
        )
        return 2
    dispatch = {
        "pre-commit": pre_commit,
        "commit-msg": commit_msg,
        "pre-push": pre_push,
        "post-checkout": post_checkout,
    }
    fn = dispatch.get(argv[0])
    if fn is None:
        print(f"hooks_impl.py: unknown hook '{argv[0]}'", file=sys.stderr)
        return 2
    return fn(argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
