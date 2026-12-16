# gotchas — environment, tool and library quirks

One line per quirk discovered, newest last:
`- PR-NN: <library/tool> — <the quirk> — <the fix or workaround>.`
The auditor checks that a PR whose DEVIATIONS mentions a surprise also records it here — a
surprise that only lives in a PR description is not memory. A quirk that needs a rule change
becomes a harness PR (reserved: the decider drafts it, the human merges it).

Seeded with harness lessons that transfer to any project:

- harness: git — a missing hook counts as success; an unset or wrong `core.hooksPath` means every
  commit passes unenforced, silently — preflight `git config core.hooksPath` in every worktree.
- harness: Claude Code — agent types resolve only from the session's workspace root (and the
  user's home); a session opened elsewhere silently falls back to hand-carried briefs — launch
  the orchestrator from the project root and check the types resolve before dispatching.
- harness: Claude Code — `.claude/settings.json` hooks are read at session start, not
  hot-reloaded — test a hook change in a fresh session.
- harness: subagents — a background command still running when a subagent returns is lost —
  detach long commits with a status file and poll in the foreground (`coder.md` §Long commits).
- harness: worktrees — unkeyed scratch paths (`.agent/pr_body.md`) let two workers overwrite each
  other's PR body — one worktree per worker, beside the toplevel.
- harness: refactor — a refactor can erase error-message specifics while the suite stays green —
  error text is spec: a changed message is a red → green cycle.
- harness: budgets — trims made to fit a LOC budget were reverted in review — over budget means a
  split proposal, never a trim.
- harness: local CI — a local interpreter newer than CI's lets newer stdlib APIs slip past ruff
  and mypy — state the gap; review new code for it, or pin the local interpreter.
- harness: Python (Windows) — `read_text()` without `encoding=` uses the locale codepage and
  mis-decodes UTF-8 (the em dash in handoff headings) — always pass `encoding="utf-8"`.
- harness: Python — `python -` (script from stdin) can hang under an agent shell — write the
  script to a file under tmp/ and run it (`scripts/claude_hooks.py guard-python-stdin`).
