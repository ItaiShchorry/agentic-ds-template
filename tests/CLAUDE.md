# tests/ — TDD protocol, fixtures, the harness tests

## Purpose
Every `test_*.py` for `src/template_pkg/`, the shared fixtures (`conftest.py`), and the harness
tests under `tests/tooling/` (they drive real `git commit`s through the hooks in scratch repos).
The protocol lives in `plan/RULES.md` §6; mechanics in `.claude/skills/tdd-protocol/SKILL.md`.

## Invariants
- red (tests/ only, staged tests must FAIL) → green (src/+tests/, must PASS) → refactor (no
  assert line changed) → docs. At least one red before the first green on every branch.
- **Assert behaviour, not implementation.** A test that breaks when a private helper is renamed
  but not when the public contract is violated tests the wrong thing.
- Seed 1337 everywhere randomness appears; floats via `pytest.approx` with explicit tolerance.
- No network in unit tests: anything touching a download or a service is
  `@pytest.mark.integration`.
- **Absolute imports only**; tests/ is not a package. A relative import makes the hooks run the
  whole suite.
- **Never write into the real repo.** Write under `tmp_path`; never `.agent/` or a fixed path
  (the suite runs under xdist, and a fixed path races itself).
- Data in tests is synthetic, generated in code with the seed, separable by construction — a
  quality-test failure means the code, not the data. Never real data.

## Fast suite
    pytest -m "not integration and not slow" -q    # the inner loop: green + refactor hooks
    pytest -m "not integration" -q                 # everything offline: pre-push, CI, the DoD
A new test is in the fast suite unless you mark it. Mark `@pytest.mark.slow` only when it costs
more than ~0.5 s **and** guards something the commit under test could not plausibly have broken
(harness machinery, statistical claims needing many trials). `integration` means network or a
service; `slow` means deterministic and offline but expensive. Never use one for the other.
Budget: the fast suite stays under 30 s.
The hooks run a **selected subset** (`scripts/test_select.py`): a test that reaches its target
only through a dynamic import or a file read at runtime is invisible to the graph and runs
locally only when its own file changes. A `FLAKY?` line means a test failed with unchanged
inputs: fix the test, do not retry.
**A test must pass both serially and under xdist** (`-n 4` pre-push, `-n auto` CI).

## Fixture inventory (add a line per new fixture)
- `conftest.py::rng` — a seeded `random.Random`.
- `conftest.py::examples` — twenty labelled `Example`s in time order, separable on `x`.

## Traps
- A red commit whose test collects zero test functions exits 5: the hook rejects it as "did not
  fail", but it is easy to write a red test that imports nothing.
- `tests/tooling/` tests build scratch repos under `tmp_path`; never assert against this repo's
  own git state.

## Definition of done for this package
A new test costing more than ~0.5 s carries `@pytest.mark.slow` or the PR says why it earns its
place in the inner loop. Fixture inventory updated when a fixture is added.
