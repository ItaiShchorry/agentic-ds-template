# Findings register

**What this is.** One row per finding that must survive a hand-off between sessions and between
milestones. That includes:
- every failed or presence-only exit bar;
- every diagnosis cause;
- every spike verdict (promote, drop or inconclusive — nulls and invalid tests included);
- every opt-in knob waiting for a "flip the default at exit" ruling;
- every insight lever with a large effect and a tight CI;
- every taken scout pick;
- every learnings-review row (`M<n>-L<k>`).

**Why it exists.** Without it, findings are dropped or re-discovered at hand-offs: a failed bar
silently leaves every later exit, a diagnosis is made twice at extra cost, a fix behind an
opt-in flag is invisible to new code paths. A result that is not a row is lost at the next
design session.

**Rules**
- **Status values:**
  - `open`: it has an owner (a milestone plus an E-id, or a PR, or a spike) and is not resolved.
  - `unowned`: it has no owner. This is a design-session defect.
  - `resolved`: evidence is linked.
  - `retired`: an ORCH or human ruling is linked.
  - `parked`: a human direction to keep in mind; not work yet.
- **A failed exit bar carries forward by default.** Its row stays `open` until a later E-id
  re-tests it, or a ruling retires it.
- **Opt-in knob rows name the exit that rules on them.** The showcase lists every one still
  unflipped.
- **A wave close-out or showcase may own a new row by the next design session** ("M<n+1>
  design") without an E-id or PR; that session must map it.
- **The milestone design session maps every `open` or `unowned` row** to an E-id or a PR in the
  new brief, or retires it by a logged ruling. A brief that leaves a row unmapped is incomplete
  (`.claude/skills/milestone-design/SKILL.md`).
- **Who writes rows:** wave close-outs and showcases (`orchestrate`, `showcase`), spike
  verdicts after the methodologist's `accept`, learnings reviews, taken scout picks.
- **Team mode:** every row names an owner (a person, plus the E-id, PR or spike), and the design
  review walks the open rows with them.
- Edit rows in place. When a row closes, link the closing evidence and keep the row.
- Ids: `M<n>-<letter><k>` (milestone findings), `S<k>-<j>` (spike findings), `M<n>-L<k>`
  (learnings review), `scout-<issue>-P<k>` (scout picks).

## Open and unowned

| id | finding | source | owner | status |
|---|---|---|---|---|

## Resolved, retired, parked

| id | finding | source | closed by | status |
|---|---|---|---|---|
