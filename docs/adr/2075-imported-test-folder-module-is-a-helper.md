# 2075. A test-folder module a sibling imports is a helper, not a script

- Date: 2026-12-28
- Decided by: Designer-Dan2x, on Orc-Dan2x #18287 (trial F8, zonetool #18286)

## What changed in the spec

zone/docs/SPEC.md, the rule for a `.py` directly in a repo test folder: one with no test functions that a sibling
`.py` in the same folder (`conftest.py` included) imports is a helper and is not planned. One no sibling imports
still runs as `python3 FILE`. This holds for a file with `__main__` too: once a sibling imports it, it is a helper (Orc #18368).

## Why

The §16.7 trial ran `v2/tests/integration/hc_team_support.py`, a support module, as a script leg, and the zone
integration tests failed. `tests/unit/landing_cases.py` and `tests/unit/land_review_cases.py` are the same kind of
module. The `land-*` script fixtures are imported by no sibling and stay scripts.
