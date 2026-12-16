#!/bin/sh
# scripts/new_pr.sh — start a branch with hooks installed and phase unset.
#   scripts/new_pr.sh NN slug    -> pr-NN-slug  (tag PR-NN; task file plan/tasks/PR-NN.md)
#   scripts/new_pr.sh plan slug  -> plan/slug   (tag PLAN; no task file — plan/RULES.md #6)
#   scripts/new_pr.sh spike id    -> spike/id    (tag SPIKE; research track, docs/bench/spikes/)
set -eu
if [ $# -lt 2 ]; then
    echo "usage: scripts/new_pr.sh <NN|plan|spike> slug" >&2
    exit 2
fi
SLUG=$2
if [ "$1" = "plan" ]; then
    # A plan-expansion / task-file-generation PR implements no numbered task, so it must
    # not squat on a pr-NN a real task file will need.
    BRANCH="plan/${SLUG}"
    NEXT="No task file: a plan/ branch implements no numbered task; commits tag PLAN."
elif [ "$1" = "spike" ]; then
    # Research track: the report and its committed inputs only. `scripts/tdd spike` scopes
    # commits to tmp/** and docs/bench/spikes/**.
    BRANCH="spike/${SLUG}"
    NEXT="Spike: copy docs/bench/spikes/TEMPLATE.md; run \`scripts/tdd spike\`; commits tag SPIKE."
else
    NN=$(printf "%02d" "$1")
    BRANCH="pr-${NN}-${SLUG}"
    NEXT="Task file: plan/tasks/PR-${NN}.md"
fi
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(dirname "$SCRIPT_DIR")
cd "$ROOT"
# core.hooksPath resolves against the git TOPLEVEL, not this directory. They are the same
# in a flat clone (--show-prefix is empty, so the value stays "scripts/hooks"), but differ
# when the project sits below the toplevel — a monorepo subdirectory checkout. There a bare
# "scripts/hooks" points outside the project, git finds no hook, and every commit passes
# unenforced *silently*, because a missing hook is not an error to git.
git config core.hooksPath "$(git rev-parse --show-prefix)scripts/hooks"
git checkout -b "$BRANCH"
# dirname, not $STATE_DIR: a plan/<slug> branch nests one level deeper than pr-NN-slug.
STATE_FILE="$ROOT/.agent/state/$BRANCH.json"
mkdir -p "$(dirname "$STATE_FILE")"
printf '{"phase": null}' > "$STATE_FILE"
echo "$NEXT"
