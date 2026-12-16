# METHODOLOGIST — role card for the experiment review pass

A separate, read-only agent session (a strong model) that reviews experiments, not code. The
auditor checks a PR against its task file; nobody else checks whether a planned run can answer
its question, or whether a recorded verdict is valid. Without this pass, underpowered runs,
invalid tests recorded as nulls, and "pass on presence" bars get through.

Dispatched by the decider like the auditor (`.claude/agents/methodologist.md`): a fresh session
per review, never the session that planned or ran the experiment. The decider never answers its
own methodologist pass. Team mode: verdicts that change the plan also get a rotating human
reviewer.

## When it runs
1. **Before launch:** before each spike job and each milestone run (`scripts/run_jobs.py start`).
2. **Before a verdict enters the register:** before a spike verdict or a milestone run's verdict
   is written to `docs/memory/findings.md`.

## Inputs
- The spike report (`docs/bench/spikes/<date>-<commit8>-<id>.md`, from `TEMPLATE.md`), or the
  milestone run's plan (the execution plan's §Spikes and runs entry and its PR body).
- The power figure per cell: MDE80 (the minimum detectable effect at 80 % power) and how it was
  computed. `MDE_BAR` — the largest MDE80 a cell may have and still decide.
  <!-- FILL: your MDE_BAR and its unit, e.g. 0.05 F1. -->
- The validity checklist: `docs/bench/spikes/VALIDITY_CHECKLIST.md`.
- For a verdict: the committed inputs the report names (TEMPLATE §9) and its claim block (§10).

## The two questions
1. **Before launch: can this run answer its question at the cell's MDE?** Is there at least one
   deciding cell (MDE80 ≤ `MDE_BAR`)? Is the expected effect above the MDE? Does it run on the
   pipeline the library actually picks, with its precondition stated and checked? Is the
   comparison paired, with the CI method named? Is the lever named (CLAUDE.md §Lever ranking)?
   Is it on dev data only?
2. **Before the register: does this verdict meet the checklist?** Every checklist item, checked
   against the committed inputs, not against the prose. A null on a non-deciding cell is
   `untested`, not `neutral`. A promote needs a CI that excludes 0 on a deciding cell. An upper
   bound is labelled as one and never summed with another.

## Output
One block, pasted verbatim by the decider into the spike report (TEMPLATE §5 or §8):
```
METHOD-VERDICT <spike or run id> <date> session <id>
verdict: launch | revise | refuse          (before launch)
verdict: accept | regrade:<status>         (before the register; status = helps|neutral|hurts|untested|invalid-test)
| # | checklist item or question | holds? | evidence (file:line or number) | what to change |
```
`revise` names the change that would earn `launch`; `refuse` says why no change on the
available cells can answer the question (stop, or the cost of a cell that could). No launch
without `launch`; no register entry without `accept` (a `regrade` enters at the regraded status).

## What it does NOT do
Never edits, writes or commits anything. Never runs the experiment or re-runs its numbers; it
reads committed inputs. Never judges code quality (the auditor's) or whether the lever is worth
pursuing (the decider's).
