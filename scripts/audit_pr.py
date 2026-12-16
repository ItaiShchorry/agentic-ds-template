"""scripts/audit_pr.py — mechanical PR self-audit (plan/RULES.md §5, the DoD).

stdlib + git only: this must run cleanly on a broken branch, so it never imports the
package under test. Prints a PASS/FAIL table and writes machine-readable JSON.

Checks: frozen zone, DEVIATIONS present, LOC budget, TDD history, coverage delta >= 0, doc
line caps, handoff entry, Acceptance byte-match, and that a task file cites its spike or declares
itself infrastructure (the spike rule, plan/SPLIT_GUIDE.md; on by default, `--no-spike-cited`
skips it).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

from project_config import CONTRACTS_PREFIX, PKG
from tdd_common import (
    HANDOFF_DIR,
    current_branch,
    expected_tag,
    handoff_file,
    read_handoff,
    root_dir,
    run,
)

HANDOFF_HEADING_RE = re.compile(r"(?m)^##\s+PR-(\d+)\s+\S+\s+—\s+(.+)$")
DEVIATIONS_RE = re.compile(r"(?m)^#+\s*DEVIATIONS\b")
DOC_GLOBS = (
    "CLAUDE.md",
    f"src/{PKG}/*/CLAUDE.md",
    f"src/{PKG}/CLAUDE.md",
    "tests/CLAUDE.md",
    ".claude/skills/*/SKILL.md",
)


@dataclass
class Check:
    id: str
    passed: bool
    detail: str


def _read_text(path: Path) -> str:
    # Path.read_text() with no explicit encoding falls back to the platform's
    # locale-preferred encoding (cp1252 on Windows), which silently mis-decodes
    # UTF-8 multi-byte characters (e.g. the em-dash in HANDOFF.md's template) —
    # every repo file here is UTF-8, so decode as UTF-8 explicitly.
    return path.read_text(encoding="utf-8")


def _pr_number(branch: str) -> str | None:
    tag = expected_tag(branch)
    if tag is None or not tag.startswith("PR-"):
        return None
    return tag.split("-", 1)[1]


def diff_files(root: Path, base: str) -> list[str]:
    out = run(
        ["git", "diff", "--name-only", f"{base}...HEAD", "--relative"], cwd=root, check=False
    ).stdout
    return [line for line in out.splitlines() if line]


def diff_loc(root: Path, base: str) -> int:
    out = run(
        ["git", "diff", "--numstat", f"{base}...HEAD", "--relative"], cwd=root, check=False
    ).stdout
    total = 0
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added, removed, path = parts
        if not (
            path.startswith("src/") or path.startswith("tests/") or path.startswith("walkthroughs/")
        ):
            continue
        if added == "-" or removed == "-":  # binary file
            continue
        total += int(added) + int(removed)
    return total


def check_frozen_zone(root: Path, branch: str, base: str) -> Check:
    contract_files = [f for f in diff_files(root, base) if f.startswith(CONTRACTS_PREFIX)]
    if not contract_files:
        return Check("frozen_zone", True, "no contracts/ changes in diff")
    if branch.startswith("contract-change/"):
        return Check("frozen_zone", True, f"contract-change branch; touches {contract_files}")
    return Check("frozen_zone", False, f"frozen-zone diff on branch '{branch}': {contract_files}")


def check_deviations(root: Path) -> Check:
    pr_body = root / ".agent" / "pr_body.md"
    if not pr_body.exists():
        return Check("deviations", False, ".agent/pr_body.md not found")
    if not DEVIATIONS_RE.search(_read_text(pr_body)):
        return Check("deviations", False, ".agent/pr_body.md is missing a DEVIATIONS heading")
    return Check("deviations", True, "DEVIATIONS heading present")


def load_budgets(root: Path) -> dict[str, int]:
    path = root / "scripts" / "budgets.toml"
    if not path.exists():
        return {}
    with path.open("rb") as f:
        return tomllib.load(f)


def check_loc_budget(root: Path, branch: str, base: str) -> Check:
    nn = _pr_number(branch)
    if nn is None:
        return Check("loc_budget", True, f"branch '{branch}' has no PR number; skipped")
    key = f"PR-{nn}"
    budget = load_budgets(root).get(key)
    if budget is None:
        return Check(
            "loc_budget", True, f"no budget entry for {key} in scripts/budgets.toml; skipped"
        )
    actual = diff_loc(root, base)
    if actual > budget:
        return Check("loc_budget", False, f"diff LOC {actual} exceeds {key} budget {budget}")
    return Check("loc_budget", True, f"diff LOC {actual} <= {key} budget {budget}")


def check_tdd_audit(root: Path, base: str) -> Check:
    script = root / "scripts" / "audit_tdd.py"
    result = run([sys.executable, str(script), "--base", base], cwd=root, check=False)
    lines = result.stdout.strip().splitlines()
    detail = lines[-1] if lines else "(no output)"
    return Check("tdd_audit", result.returncode == 0, detail)


def _local_coverage(root: Path) -> float | None:
    if not (root / ".coverage").exists():
        return None
    result = run(
        [sys.executable, "-m", "coverage", "report", "--format=total", "--precision=2"],
        cwd=root,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def _git_path(root: Path, *args: str) -> Path | None:
    result = run(["git", "rev-parse", *args], cwd=root, check=False)
    out = result.stdout.strip()
    return Path(out) if result.returncode == 0 and out else None


def _coverage_baseline_file(root: Path) -> Path | None:
    local = root / ".agent" / "coverage-main.txt"
    if local.exists():
        return local
    # A linked worktree has no baseline; the main checkout keeps it (nested project layout).
    common = _git_path(root, "--path-format=absolute", "--git-common-dir")
    own = _git_path(root, "--show-toplevel")
    if common is None or own is None or common.name != ".git":
        return None
    try:
        rel = root.resolve().relative_to(own.resolve())
    except ValueError:
        return None
    main = common.parent / rel / ".agent" / "coverage-main.txt"
    return main if main.exists() else None


def check_coverage(root: Path, coverage_arg: float | None) -> Check:
    baseline_file = _coverage_baseline_file(root)
    if baseline_file is None:
        return Check("coverage", True, "no stored baseline yet (.agent/coverage-main.txt); skipped")
    raw = baseline_file.read_text(encoding="utf-8", errors="replace").strip()
    try:
        baseline = float(raw)
        if not math.isfinite(baseline):
            raise ValueError(raw)
    except ValueError:
        detail = f"malformed coverage baseline {baseline_file}: {raw[:40]!r}"
        return Check(
            "coverage",
            False,
            detail + ". Remedy: rewrite it as one finite number from main's coverage total.",
        )
    current = coverage_arg if coverage_arg is not None else _local_coverage(root)
    if current is None:
        return Check("coverage", True, "current coverage not measured; pass --coverage to enable")
    delta = current - baseline
    detail = f"coverage {current:.2f}% vs main baseline {baseline:.2f}% (delta {delta:+.2f})"
    if not baseline_file.is_relative_to(root):
        detail += " (baseline from main checkout)"
    if delta < 0:
        return Check("coverage", False, detail)
    return Check("coverage", True, detail)


def check_doc_caps(root: Path) -> Check:
    bad = []
    for pattern in DOC_GLOBS:
        for path in root.glob(pattern):
            cap = 200 if path.name == "CLAUDE.md" else 150
            n = len(_read_text(path).splitlines())
            if n > cap:
                bad.append(f"{path.relative_to(root).as_posix()} has {n} lines (cap {cap})")
    if bad:
        return Check("doc_caps", False, "; ".join(bad))
    return Check("doc_caps", True, "all CLAUDE.md/SKILL.md within line caps")


def check_handoff_entry(root: Path, branch: str) -> Check:
    nn = _pr_number(branch)
    if nn is None:
        return Check("handoff_entry", True, f"branch '{branch}' has no PR number; skipped")
    # The branch's own file first, the archive second: a shared rolling file made two
    # concurrent PRs hit the identical hunk every time.
    found = read_handoff(root, branch)
    if found is None:
        return Check(
            "handoff_entry",
            False,
            f"no handoff for PR-{nn}. Remedy: write {HANDOFF_DIR}/{handoff_file(branch)}.",
        )
    text, source = found
    entry = next((m for m in HANDOFF_HEADING_RE.finditer(text) if m.group(1) == nn), None)
    if entry is None:
        return Check(
            "handoff_entry",
            False,
            f"no entry for PR-{nn} in {source}. "
            f"Remedy: write {HANDOFF_DIR}/{handoff_file(branch)}.",
        )
    status = entry.group(2).strip()
    if "stale" in status.lower():
        return Check("handoff_entry", False, f"PR-{nn} status reads stale in {source}: '{status}'")
    return Check("handoff_entry", True, f"PR-{nn} status: '{status}' ({source})")


def _extract_section(text: str, heading: str) -> str | None:
    m = re.search(rf"(?m)^##\s+{re.escape(heading)}\s*$", text)
    if not m:
        return None
    start = m.end()
    tail = text[start:]
    next_m = re.search(r"(?m)^##\s+\S", tail)
    return tail[: next_m.start()] if next_m else tail


def _normalize_trailing_whitespace(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines())


def _roadmap_spec_path(text: str, nn: str) -> str | None:
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 6 and cells[0] == nn:
            return cells[5]
    return None


def check_acceptance_match(root: Path, branch: str) -> Check:
    nn = _pr_number(branch)
    if nn is None:
        return Check("acceptance_match", True, f"branch '{branch}' has no PR number; skipped")
    roadmap = root / "plan" / "ROADMAP.md"
    if not roadmap.exists():
        return Check("acceptance_match", True, "plan/ROADMAP.md not found; skipped")
    spec_path = _roadmap_spec_path(_read_text(roadmap), nn)
    if spec_path is None or "IMPLEMENTATION_PLAN.md" in spec_path:
        return Check("acceptance_match", True, "spec is the monolith or unresolved; skipped")
    task_file = root / spec_path
    pr_body = root / ".agent" / "pr_body.md"
    if not task_file.exists() or not pr_body.exists():
        return Check("acceptance_match", False, f"missing {spec_path} or .agent/pr_body.md")
    task_block = _extract_section(_read_text(task_file), "Acceptance")
    body_block = _extract_section(_read_text(pr_body), "Acceptance")
    if task_block is None or body_block is None:
        return Check(
            "acceptance_match", False, "Acceptance heading missing from task file or pr_body.md"
        )
    if _normalize_trailing_whitespace(task_block) != _normalize_trailing_whitespace(body_block):
        return Check(
            "acceptance_match",
            False,
            f"pr_body.md's Acceptance block doesn't byte-match {spec_path}",
        )
    return Check("acceptance_match", True, f"Acceptance block byte-matches {spec_path}")


SPIKE_CITE_RE = re.compile(r"Spike:\s*docs/bench/spikes/\S+\.md\s*(?:→|->)\s*promote")
INFRA_RE = re.compile(r"Track:\s*product\s*\((?:infrastructure|correctness)\)")


def check_spike_cited(root: Path, branch: str) -> Check:
    """The spike rule, mechanically: a task file's `## Why` cites a promoted spike report that
    exists, or says `Track: product (infrastructure)` / `(correctness)`. Opt-in (--spike-cited):
    switching it on for every PR is the maintainer's call (docs/TEMPLATE_NOTES.md)."""
    nn = _pr_number(branch)
    if nn is None:
        return Check("spike_cited", True, f"branch '{branch}' has no PR number; skipped")
    roadmap = root / "plan" / "ROADMAP.md"
    spec_path = _roadmap_spec_path(_read_text(roadmap), nn) if roadmap.exists() else None
    if spec_path is None or not (root / spec_path).exists():
        return Check("spike_cited", False, f"no task file found for PR-{nn} in plan/ROADMAP.md")
    why = _extract_section(_read_text(root / spec_path), "Why") or ""
    if INFRA_RE.search(why):
        return Check("spike_cited", True, f"{spec_path} declares the product track (exempt)")
    m = SPIKE_CITE_RE.search(why)
    if m is None:
        return Check(
            "spike_cited",
            False,
            f"{spec_path} ## Why cites no promoted spike. Remedy: add "
            "`Spike: docs/bench/spikes/<file>.md → promote`, or `Track: product (infrastructure)`.",
        )
    cited = m.group(0).split()[1]
    if not (root / cited).exists():
        return Check("spike_cited", False, f"{spec_path} cites {cited}, which does not exist")
    return Check("spike_cited", True, f"{spec_path} cites {cited}")


def run_all_checks(
    root: Path, branch: str, base: str, coverage_arg: float | None, spike_cited: bool = True
) -> list[Check]:
    extra = [check_spike_cited(root, branch)] if spike_cited else []
    return [
        check_frozen_zone(root, branch, base),
        check_deviations(root),
        check_loc_budget(root, branch, base),
        check_tdd_audit(root, base),
        check_coverage(root, coverage_arg),
        check_doc_caps(root),
        check_handoff_entry(root, branch),
        check_acceptance_match(root, branch),
        *extra,
    ]


def print_table(branch: str, checks: list[Check]) -> None:
    print(f"audit_pr: branch '{branch}'")
    for c in checks:
        status = "PASS" if c.passed else "FAIL"
        print(f"  {status:4}  {c.id:18} {c.detail}")


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="main")
    parser.add_argument("--coverage", type=float, default=None)
    parser.add_argument("--json", default=None)
    parser.add_argument(
        "--spike-cited",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="enforce the spike rule (default on; --no-spike-cited skips it)",
    )
    args = parser.parse_args(argv)

    root = root_dir()
    branch = current_branch(root)
    checks = run_all_checks(root, branch, args.base, args.coverage, args.spike_cited)
    print_table(branch, checks)

    json_path = Path(args.json) if args.json else root / ".agent" / "audit_pr.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps({"branch": branch, "checks": [asdict(c) for c in checks]}, indent=2),
        encoding="utf-8",
    )
    print(f"JSON: {json_path}")

    if all(c.passed for c in checks):
        print("audit_pr: PASS")
        return 0
    print("audit_pr: FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
