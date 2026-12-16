# HANDOFF — the inter-session baton

No session remembers the last one, so memory is files. Each branch keeps its **own** handoff
file under `docs/memory/handoff/`, named for the branch with `/` replaced by `-`
(`pr-12-feature.md`, `plan-m2-expansion.md`, `spike-s1-ceilings.md`, `wave-m2-3.md` for a wave
report). The directory is the index. Never append to a shared rolling file: two concurrent PRs
then conflict on the same hunk every time.

Written: by every branch before its session ends (golden rule 5), and amended — never
duplicated — by the fixer. Read: by the post-checkout hook and the Claude Code session-start hook
(`scripts/claude_hooks.py`), by the next session on that branch, by the auditor, by the decider.
`scripts/audit_pr.py` `handoff_entry` checks that a `pr-NN-*` branch has one, with the heading
below, and that its status does not read "stale".

## Template (copy into `docs/memory/handoff/<branch>.md`)
```markdown
## PR-NN <slug> — <status: in progress | in review | done> <date>

State: <what is done, what is committed, what is pushed; the PR number>
Traps: <what the next session would get wrong; dead ends already tried, and why they failed>
Next step: <the one next action, and the document that governs it>
Open questions: <QUESTION PR links, inbox entries, rows escalated to the decider>
```
The heading form `## PR-NN <slug> — <status>` is what `audit_pr.py` parses (em dash included).
A `plan/`, `spike/` or `wave-` file uses `## PLAN <slug> — ...`, `## SPIKE <id> — ...` or
`## WAVE M<n>-<k> — ...`.
