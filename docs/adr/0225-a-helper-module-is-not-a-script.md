# 0225: a `.py` with nothing to run is a helper, and a top-level assert makes a script

- **Date:** 2026-12-24
- **Status:** accepted. zonetool's zone-helper-not-script (79783fdfb) carries the helper rule. zonetool owes a
  fix-forward that counts a top-level `assert` as a program marker.
- **Who decided:** the designer, folding zonetool's change on Orc-Dan #48108 (zonetool #48095), and answering
  zonetool's question on module-level asserts.

## What changed in the spec

`zone/docs/SPEC.md`, the sentence on `.py` files in a repo test folder. It used to send every `.py` file without
test functions to `python3 FILE`. Now:
- a file with a `__main__`, a top-level `sys.exit` or `raise SystemExit`, or a top-level `assert` runs as
  `python3 FILE`;
- a file with no test function and none of those is a helper module. It gets no leg in any group, is listed skipped
  as `helper`, and test-one says so. An unreadable file stays a script;
- a file with test functions runs under pytest, as before.

## Why

- **A helper has nothing to run.** `zone/tests/integration/real_requests.py` is imported by tests. Run bare, it
  imports, defines functions and exits 0, which a run would count as a passing script. That is a pass from a run
  that tested nothing.
- **A top-level assert is a check.** A file of module-level asserts fails when run if an assert fails. Calling it a
  helper would drop that check without a run and without a failure, the missing evidence §28 step 1 never counts as
  a pass. Running it as a script costs one process, and at worst it runs a harmless import-time assert in a real
  helper. So the uncertain case runs.

## Options not taken

- **Asserts-only files are helpers**, as the hotfix reads them now. That silently skips a check.
- **Every function-less file stays a script**, the old text. That counts a bare import as a pass.
