# M<n> learnings review — what moved the numbers, what did not, and why

> **Provenance.** A read-only review by a fresh strong-model session (never the decider that ran
> the milestone), at main <sha>, <date>. Nothing was run, benched or edited. Process:
> `.claude/skills/learnings-review/SKILL.md`. Copy to `plan/value/M<n>-learnings-review.md`.

Short source keys: **VB** = `plan/value/M<n>-value-brief.md`, **X** = the exit report,
**S** = the sealed read, **F** = `docs/memory/findings.md`, **DEC** = the decisions files.

## 0. Bottom line
Five bullets at most. Did the milestone finish? Which held-out numbers moved, and was the
milestone's own work the cause? What was lost at hand-offs?

## 1. Did it finish?
### 1.1 Exit bars and final verdicts
| E-id | Bar (VB §1) | Final verdict | Caveat (presence-only? underpowered? invalid test?) |
|---|---|---|---|
| | | | |

### 1.2 Half-done or deferred at close
Rulings promised "after the exit" that were never made; knobs left unflipped; runs not committed.

## 2. What it achieved
### 2.1 Capabilities shipped
### 2.2 Held-out value: previous sealed read vs this one, metric [CI] against the best baseline
| cell / slice | previous | now | baseline | verdict (beats / within-ci / below) |
|---|---|---|---|---|

### 2.3 What the milestone caused vs what was already there
Attribution: which gain comes from this milestone's work, and which from a model, a default or
data that changed beside it? A gain nobody can attribute is not a milestone result.

## 3. Findings and failures it produced (numbered L1..Ln)
| # | finding | source (file:line) |
|---|---|---|

## 4. The learning-loop audit (the core)
Classes: **R** acted on and resolved · **U** acted on, unresolved · **P** planned, not yet run ·
**D** dropped or forgotten. Flags: **RE** re-discovered later at extra cost · **AH** learned by
ad-hoc digging, not by the planned diagnostics.

| # | Where it went | Class | Evidence |
|---|---|---|---|

**Patterns.** Where were findings lost (hand-offs, uncommitted scratch files, opt-in knobs that
new code paths did not use)? Which diagnoses came from planned diagnostics and which from digging?

## 5. What we can still learn
### 5.1 Ranked recommendations (for the next design session)
### 5.2 Answerable at $0 from committed artifacts, with no runs
### 5.3 Process changes that would stop findings being lost

## 6. Register rows
Every L-row that must survive the hand-off, as rows for `docs/memory/findings.md` (id `M<n>-L<k>`,
finding, source, proposed owner, status). The decider adds them in its close-out PR; the next
design session must map each one.
