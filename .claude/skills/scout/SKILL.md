---
name: scout
description: Optional weekly, self-directed outside-in agent run — reads the library's state on its own, searches the literature and the field, and files one "Library scout <date>" issue with a value assessment and up to five sourced proposals. The maintainer ticks picks; taken picks become findings rows.
---

# scout (optional module)

The learning loop learns from the project's own results. The scout brings in what the rest of
the field has learned. It is **optional**: it costs a long agent run every week plus someone's
time to review the issue, and an issue nobody reviews is waste. Keep it when the field moves
fast (DS and ML do). Switch it on by scheduling it (a cron'd headless session, e.g.
`claude -p "Run .claude/skills/scout/SKILL.md"`, or a cloud scheduled task); switch it off by
removing the schedule.

## What it is
- **Self-directed.** It gets no topic. It reads the library's state on its own: `main`'s head,
  the current milestone and its brief, the last sealed read and `docs/status.md`, the "Not yet"
  list in `docs/capabilities.md`, `docs/memory/findings.md`, and every earlier scout issue
  (`gh issue list --search "Library scout" --state all`). Steering it toward chosen topics
  crowds out what it would find unprompted; a directed focus, if ever used, is labelled as such.
- **Outside-in.** Web search and fetch: papers, library releases, competition write-ups,
  practitioner reports. Every claim has a link.
- **Read-only on the repo.** It never edits, commits or opens a PR. Its only output is one issue.

## The issue (`.github/ISSUE_TEMPLATE/scout-report.md`)
Title `Library scout <YYYY-MM-DD>`. Body, in order:
1. **State read:** main sha, current milestone and wave, last sealed read.
2. **Areas covered**, and how many proposals are outside raw scores (speed, usability,
   evaluation integrity, data/labels).
3. **Previous scouts:** what was taken, split or declined. **A declined or unticked proposal is
   not repeated** unless there is new evidence, which is then named.
4. **Value assessment:** where the library stands against vanilla baselines on held-out data,
   what a competent team would get without the library, and the **trend since the last scout**
   (better / flat / worse, and why).
5. **Priority table:** `| # | title | Priority | placement |` for P1..P5 (five at most).
6. **One section per proposal**, as a task-list item `- [ ] P<k> (<priority>): <title>`, with:
   area · priority reason · the gap (with repo evidence: file, finding id, report) · the idea ·
   linked sources · expected effect (and on which lever, CLAUDE.md §Lever ranking) · rough cost
   · suggested placement (which milestone, spike or wave) · what would falsify it.
Propose spikes, not builds: a quality idea enters as a spike under the spike rule.

## How picks are taken
- The maintainer (team: the milestone DRI) **ticks** the proposals to take and comments the
  decision. Picks are ticked, not discussed away.
- The decider adds each taken pick to `docs/memory/findings.md` (id `scout-<issue>-P<k>`,
  status `open` with an owner, or "M<n+1> design") so the next design session must map it.
  Team mode: a taken pick is assigned like any other unit — a spike or a PR with an owner — and
  a declined one is recorded with its reason.
- Close the issue once its picks are in the register.

## Rules
- Every source is linked; uncited claims are cut.
- No more than five proposals; a ranked short list beats a long one.
- Separate "the field shows X works" from "X would work here": the second needs a spike.
- Spend: the scout's own run is the only cost. It never launches runs or paid services.
