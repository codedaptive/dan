# 0246: Test functions win over a top-level assert

- **Status:** accepted. Built as `_runs_under_pytest`.
- **Date:** 2026-12-24
- **Who decided:** the designer, on land #50366 via Orc-Dan #50415.

## What changed in the spec

zone/docs/SPEC.md, the test-file runner paragraph: a top-level `assert` makes a `.py` file run as `python3 FILE`
only when the file has no test function. A file with test functions and a top-level `assert`, and no `__main__` or
top-level exit, runs under pytest.

## Why

- **Nothing goes unrun under pytest.** pytest imports the file, which runs the top-level assert, and then calls every
  test function. `python3 FILE` runs the assert and never calls the test functions, so their tests would pass
  without running.
- **The assert rule was written for scripts.** It was added so a file of plain asserts with no test function is read
  as a script, not a helper (ADR 0225). It was never meant to take a pytest file away from pytest.
- **The code already does this.** `_runs_under_pytest` follows the first sentence, so only the text changes.
