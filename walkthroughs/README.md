# walkthroughs/ — consumer code that shows the library working

Owned by the showcase PR of each milestone (phase `S`, `.claude/agents/showcaser.md`). Each
walkthrough is a script in percent format (`# %%` cells), runnable top to bottom, using the
public API only. Two modes:
- **offline**: synthetic or tiny fixture data, no network, runs in CI time. It shows
  **mechanisms, not quality**: any headline metric shown in offline mode says so.
- **real**: the dev data and real models, run by the decider at the showcase close-out to grade
  the milestone's E-ids. Never sealed data.

A library bug found here is never fixed or worked around here: mark the cell `blocked` and the
decider turns it into a task. Add the runner (`walkthroughs/_support/run_all.py`) and the
template (`walkthroughs/_TEMPLATE.py`) in the first showcase PR.
<!-- FILL: the walkthrough list as it grows: id, title, capabilities shown. -->
