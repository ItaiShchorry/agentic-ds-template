---
name: learnings-review
description: End-of-milestone learnings review by a fresh read-only reviewer — what moved the numbers, what did not, why, and which findings were lost at hand-offs. Produces plan/value/M<n>-learnings-review.md and findings-register rows the next design must map.
---

# learnings-review

After each milestone's showcase merges and before the next design session, a fresh read-only
reviewer asks: did the milestone finish, what moved the held-out numbers, was it *this
milestone's* work that moved them, and what did we learn — or lose — on the way. The register
rows it produces are the only hand-off the next design session is guaranteed to read.

## Who runs it
The decider dispatches a **fresh session** (a strong model, read-only: the `auditor` agent type
briefed with this skill in place of its role card). Never the decider that ran the milestone:
the point is a read that is not anchored on its own story. Nothing is run, benched or edited;
small read-only reads of committed JSON are allowed and named.

## Inputs (the brief names them; the reviewer reads them, not summaries)
- `plan/value/M<n>-value-brief.md` (E-ids, decision, §6 Retro) and the execution plan.
- The exit report and the sealed read (`docs/bench/`, `docs/bench/sealed_reads.md`).
- `docs/memory/findings.md`, the decisions and handoff files of the milestone's branches,
  `docs/memory/gotchas.md`, `docs/status.md`.
- The previous learnings review, the spike reports of the milestone, accepted scout picks.

## Steps
1. Copy `plan/value/LEARNINGS_REVIEW_TEMPLATE.md` to `plan/value/M<n>-learnings-review.md`
   (the reviewer returns the text; the decider commits it in a `docs(PLAN)` commit).
2. **§1 Did it finish?** Every exit bar with its final verdict and caveat. Flag every pass on
   presence only, every underpowered read, every invalid test recorded as a result, every ruling
   promised "after the exit" and never made.
3. **§2 What it achieved.** Held-out value against the previous sealed read, with CIs, per
   cell. **Attribution:** separate what the milestone's work caused from what changed beside it
   (a model swap, a default, data). Make any comparison nobody made if committed data allows.
4. **§3 Findings it produced**, numbered L1..Ln, each with file:line evidence.
5. **§4 The learning-loop audit.** For each L-row and each open row of the previous review:
   R (resolved) · U (unresolved) · P (planned) · D (dropped); flags RE (re-discovered at extra
   cost) and AH (found by ad-hoc digging, not the planned diagnostics). Then the patterns:
   where findings were lost (hand-off lists, uncommitted scratch files, opt-in knobs new code
   paths did not use).
6. **§5 Ranked recommendations** for the next design, what is answerable at $0 from committed
   artefacts, and process changes that would stop findings being lost.
7. **§6 Register rows.** Every L-row that must survive, as `M<n>-L<k>` rows.

## After the review (the decider)
- Commit the review; add its rows to `docs/memory/findings.md` (status `unowned` until the next
  design maps them, or owned by "M<n+1> design").
- A process recommendation that needs a rule change becomes a harness PR (reserved: drafted by
  the decider, merged by the human). One that needs no rule change goes into the skill or card
  it concerns, on a `plan/` branch.
- Run the strategy stop rule count with the review's §2 attribution in hand.

## Rules
- Evidence over narrative: every claim cites a file and line, a commit, or a number.
- A failed bar is never quietly dropped: it carries forward until re-tested or retired.
- "Not attributable" is a valid and important answer; it feeds the strategy stop rule.
- The review does not propose the next milestone's scope; it supplies the evidence for it.
