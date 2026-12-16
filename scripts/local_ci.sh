#!/usr/bin/env bash
# scripts/local_ci.sh — run the CI checks locally, for when GitHub Actions is off (solo mode).
# Merge gate 1 (docs/agents/ORCHESTRATOR.md §Merge gates) is then this script exiting 0 on the
# PR's current head SHA, with its last line pasted in a PR comment.
#
#   bash scripts/local_ci.sh <pr-number>
#
# Runs the same jobs as .github/workflows/ci.yml (lint, format, types, the full not-integration
# suite with the coverage gate, the TDD history audit) in a fresh detached worktree at the PR
# head, so no hook, stale index or local edit interferes. Always runs the full suite.
#
# Known gap to state in your gotchas: this uses whatever interpreter you have; CI pins one
# (python-version in ci.yml). A newer local Python lets newer stdlib APIs slip past.
set -uo pipefail
pr="${1:?usage: local_ci.sh <pr-number>}"
here="$(cd "$(dirname "$0")/.." && pwd)"           # the project dir of the main checkout
prefix="$(git -C "$here" rev-parse --show-prefix)"  # empty unless the project is nested
if [ -x "$here/.venv/bin/python" ]; then py="$here/.venv/bin/python"
elif [ -x "$here/.venv/Scripts/python.exe" ]; then py="$here/.venv/Scripts/python.exe"
else py="$(command -v python || command -v python3)"; fi
cov_floor="${COV_FLOOR:-85}"   # FILL: your coverage floor; keep ci.yml in step
pkg="$(cd "$here/scripts" && "$py" -c 'import project_config; print(project_config.PKG)')"
git -C "$here" fetch -q origin main "pull/$pr/head:refs/localci/pr-$pr" --force \
  || { echo "LOCAL-CI ERROR PR #$pr: fetch failed"; exit 2; }
sha="$(git -C "$here" rev-parse "refs/localci/pr-$pr")"
want="$(gh pr view "$pr" --json headRefOid -q .headRefOid)"
[ "$sha" = "$want" ] || { echo "LOCAL-CI ERROR PR #$pr: fetched $sha, PR head is $want"; exit 2; }
git -C "$here" merge-base --is-ancestor origin/main "$sha" \
  || { echo "LOCAL-CI FAIL PR #$pr head $sha: not rebased onto current origin/main"; exit 1; }
wt="$here/tmp/localci-pr$pr"   # inside the project; tmp/ is git-ignored
git -C "$here" worktree remove --force "$wt" 2>/dev/null
git -C "$here" worktree add -q --detach "$wt" "$sha" || exit 2
cd "$wt/$prefix" || exit 2
export PYTHONPATH="$PWD/src" PYTHONIOENCODING=utf-8
fail=()
run() { local name="$1"; shift; echo "== $name"; "$@" || fail+=("$name"); }
run lint        "$py" -m ruff check .
run format      "$py" -m ruff format --check .
run types       "$py" -m mypy --strict src/
run unit        "$py" -m pytest -m "not integration" -n 4 -q -p no:cacheprovider \
                  --cov="$pkg" --cov-fail-under="$cov_floor"
run tdd-audit   "$py" scripts/audit_tdd.py --base origin/main
cd "$here"; git worktree remove --force "$wt"
if [ ${#fail[@]} -eq 0 ]; then
  echo "LOCAL-CI PASS PR #$pr head $sha (lint, format, mypy --strict, pytest not-integration + cov>=$cov_floor, audit_tdd)"
else
  echo "LOCAL-CI FAIL PR #$pr head $sha: ${fail[*]}"; exit 1
fi
