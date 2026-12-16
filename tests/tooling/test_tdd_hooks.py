"""The TDD phase machine, end to end, in a scratch git repo (plan/RULES.md §6).

Copies scripts/ into a fresh repo under tmp_path, installs the hooks there and drives real
`git commit`s through them: red must fail, green must pass, docs and spike are scope-only.
Slow (a few hook runs, each starting pytest), and it guards machinery that changes only in a
harness PR, so it is outside the inner loop (tests/CLAUDE.md §Fast suite).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(shutil.which("git") is None, reason="git not on PATH"),
]

FAILING_TEST = """\
from demo import double


def test_double() -> None:
    assert double(2) == 4
"""


def _env() -> dict[str, str]:
    # A hook run of this suite exports GIT_DIR and friends; a child git must not inherit them.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PROJECT_SUITE_LOCK_HELD", None)
    return env


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=repo, env=_env(), text=True, capture_output=True, check=check
    )


def _phase(repo: Path, phase: str) -> None:
    subprocess.run(
        [sys.executable, "scripts/tdd_cli.py", phase],
        cwd=repo,
        env=_env(),
        check=True,
        capture_output=True,
    )


def _write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _commit(repo: Path, msg: str, *paths: str) -> subprocess.CompletedProcess[str]:
    _git(repo, "add", *paths)
    return _git(repo, "commit", "-q", "-m", msg, check=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    shutil.copytree(
        ROOT / "scripts", repo / "scripts", ignore=shutil.ignore_patterns("__pycache__")
    )
    _write(repo, ".gitignore", ".agent/\n__pycache__/\n")
    _write(repo, "README.md", "scratch\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "scratch@example.invalid")
    _git(repo, "config", "user.name", "scratch")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "seed")  # before the hooks exist: the fixture's own setup
    _git(repo, "config", "core.hooksPath", "scripts/hooks")
    return repo


def test_red_green_docs_cycle(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "pr-01-demo")

    _phase(repo, "red")
    _write(repo, "tests/test_demo.py", FAILING_TEST)
    red = _commit(repo, "red(PR-01): double spec", "tests/test_demo.py")
    assert red.returncode == 0, red.stderr

    _phase(repo, "green")
    _write(repo, "src/demo.py", "def double(x: int) -> int:\n    return x + 1\n")
    wrong = _commit(repo, "green(PR-01): double", "src/demo.py")
    assert wrong.returncode != 0
    assert "staged tests" in wrong.stderr or "suite failed" in wrong.stderr

    _write(repo, "src/demo.py", "def double(x: int) -> int:\n    return 2 * x\n")
    green = _commit(repo, "green(PR-01): double", "src/demo.py")
    assert green.returncode == 0, green.stderr

    _phase(repo, "docs")
    _write(repo, "docs/note.md", "# note\n")
    docs = _commit(repo, "docs(PR-01): note", "docs/note.md")
    assert docs.returncode == 0, docs.stderr

    audit = subprocess.run(
        [sys.executable, "scripts/audit_tdd.py", "--base", "main"],
        cwd=repo,
        env=_env(),
        text=True,
        capture_output=True,
    )
    assert audit.returncode == 0, audit.stdout


def test_red_commit_with_passing_test_is_rejected(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "pr-02-demo")
    _phase(repo, "red")
    _write(repo, "tests/test_ok.py", "def test_ok() -> None:\n    assert True\n")
    red = _commit(repo, "red(PR-02): passes already", "tests/test_ok.py")
    assert red.returncode != 0
    assert "a red commit must FAIL" in red.stderr


def test_docs_phase_rejects_source(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "pr-03-demo")
    _phase(repo, "docs")
    _write(repo, "src/sneaky.py", "X = 1\n")
    bad = _commit(repo, "docs(PR-03): not docs", "src/sneaky.py")
    assert bad.returncode != 0
    assert "outside docs scope" in bad.stderr


def test_wrong_message_tag_is_rejected(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "pr-04-demo")
    _phase(repo, "docs")
    _write(repo, "docs/a.md", "# a\n")
    bad = _commit(repo, "docs(PR-99): wrong tag", "docs/a.md")
    assert bad.returncode != 0
    assert "message must start with 'docs(PR-04): '" in bad.stderr


def test_spike_phase_allows_reports_and_rejects_source(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "spike/s1-demo")
    _phase(repo, "spike")
    _write(repo, "docs/bench/spikes/2026-01-01-0000000-s1.md", "# Spike S1\n")
    ok = _commit(repo, "spike(SPIKE): report", "docs/bench/spikes/2026-01-01-0000000-s1.md")
    assert ok.returncode == 0, ok.stderr

    _write(repo, "src/feature.py", "X = 1\n")
    bad = _commit(repo, "spike(SPIKE): sneak a feature in", "src/feature.py")
    assert bad.returncode != 0
    assert "outside spike scope" in bad.stderr
