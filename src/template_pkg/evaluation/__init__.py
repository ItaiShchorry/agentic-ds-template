"""Evaluation: metrics, reports and the sealed-read protocol.

Stub. The rules that bind this package before any code exists:

* **Dev data is for building; held-out (sealed) data is for judging.** A sealed window is
  read once per milestone gate, by the evaluation owner (solo: the decider), logged in
  docs/bench/sealed_reads.md, reported as it is, and never optimised against. A re-read is
  allowed only when the first read produced no number.
* Spikes and dev boards never touch sealed data (docs/bench/spikes/TEMPLATE.md).
* Every metric carries its label provenance and its confidence interval; a comparison is
  paired, with a clustered bootstrap CI where examples cluster (by user, query, entity).

FILL: the metric(s) your outcome bars use, and the named baselines they compare against.
"""
