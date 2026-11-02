# TESTING

Tests run through `make zone-test-one DIR=<folder>` (one folder or file, recorded) and `make zone-test` (the zone
suite, recorded); `make zone-test-status` reads the records. In a repo with no root Makefile, codeteam's zone.mk
supplies `test-one`, which finds the Python and shell tests described below; `DIR=.` means each path in the lane's
`CODETEAM_OWNS`; an owned file runs only if it is a test by name, and with `CODETEAM_OWNS` empty `DIR=.` is refused.
In a repo with its own Makefile, that Makefile's `test-one` decides.

## Swift

- Framework: Swift Testing (kits and libs), XCTest (GUI)
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`, or `make zone-test` for the zone suite
- Example test:

## Rust

- Framework: `#[test]`, integration tests in `tests/`
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`, or `make zone-test` for the zone suite
- Example test:

## Python

- Framework: pytest; files named `test_*.py` or `*_test.py`
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder or test file>`
- Example test:

## Shell

- Framework: the `*.sh` files in a `tests/` folder, each a bash script that passes or fails by its exit status (by
  convention it prints `ok`/`PASS` and `FAIL` lines). A file named `run.sh` is never run by zone.mk's `test-one`: it
  is a manual runner.
- Location and naming:
- Fixtures and helpers:
- Run: `make zone-test-one DIR=<folder>`
- Example test:
