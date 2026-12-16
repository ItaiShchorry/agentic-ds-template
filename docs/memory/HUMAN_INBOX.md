# HUMAN_INBOX — what only the human can unblock

Written by the decider (`docs/agents/ORCHESTRATOR.md` §Reserved), newest first. Each entry:
date · what · why it blocks · the decider's recommendation. The decider keeps working on
unblocked items meanwhile; delete an entry once it is handled.

Two kinds of entry:
- **Reserved** — paid spend, credentials, repository settings, licensing, releases, harness and
  gate files, widening any agent's authority, gate decisions, the strategy review.
- **FYI — decided, tell me to revert** — a recommendable decision the decider took instead of
  waiting, logged as `ORCH` in its decisions file.

**Team mode:** this file is replaced by GitHub issues from
`.github/ISSUE_TEMPLATE/inbox-item.md`, one label per role (`role:budget`, `role:harness`,
`role:evaluation`, `role:milestone-dri`), assigned to the role's people in `OWNERS.toml`, each
role with an SLA. Agents file to the role, not to a person.

<!-- newest first below this line -->
