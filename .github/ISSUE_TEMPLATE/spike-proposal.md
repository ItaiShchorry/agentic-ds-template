---
name: Spike proposal (pre-registration)
about: Register a spike BEFORE it runs, so nobody runs it twice and nulls stay visible
title: "[spike] S<milestone>-<k>: <one-line question>"
labels: ["spike"]
---
<!-- Filled before any run. The report later copies §1-§4 from here unchanged; a change after
the methodologist's `launch` is listed as a deviation in the report. Template:
docs/bench/spikes/TEMPLATE.md. Checklist: docs/bench/spikes/VALIDITY_CHECKLIST.md. -->

**Owner:** <person + the agents they direct> · **Milestone:** · **Findings row(s) it answers:**

### 1. Question and lever
<one sentence; lever rank (CLAUDE.md §Lever ranking)>

### 2. Cells and power
| cell | dev examples | clusters | MDE80 (how computed) | deciding? (≤ MDE_BAR) |
|---|---|---|---|---|

### 3. Pipeline and precondition
<the pipeline the library picks; the precondition the script asserts>

### 4. Comparison
<base vs variant, paired; clustered CI method; metric; expected effect; or "diagnostic: no delta claimed">

### 5. Cost
<compute, wall, spend ($0 unless the budget owner approves); dev data only, never a sealed read>

### Methodologist (before launch)
<paste the METHOD-VERDICT block here once it exists: launch | revise | refuse>
