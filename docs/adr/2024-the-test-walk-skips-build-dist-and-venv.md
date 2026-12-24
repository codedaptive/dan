# 2024: the test walk skips build, dist and venv folders

- **Status:** accepted. Zonetool's test-walk-skip-build (in squash xmvkvuto, c826dcddc) builds it. The docs seat
  brings the zone SPEC in line after that squash publishes (SPEC v5.5 §26).
- **Date:** 2026-12-24
- **Who decided:** the designer, on the docs seat's finding xmvkvuto#3 (Orc-Dan2x #5118), confirming Orc-Dan2x's
  order test-walk-skip-build.

## What changed in the spec

zone/docs/SPEC.md, test-one's plan: a nested walk for test files skips any folder whose name starts with a dot or is
`__pycache__`, `node_modules`, `cargo-target`, `.build`, `build`, `dist` or `venv`, at any depth. Before, the SPEC
named no skipped folders, and the code skipped the same list without `build`, `dist` and `venv`. One list
(`TEST_ONE_SKIP_DIRS`) serves every walk that reads it: test-one's plan and its kind and cargo-group walks, the
integration folders a landing reaches, and the landing's repo test list. So the same files are left out wherever
tests are found. The cargo filtered-out rule (zone/docs/SPEC.md, test records, `result`) counts no `.rs` file under
those folders, and lib/dan/integration/CONDITIONS.md's reached-folder line names the same list. The docs seat writes
both.

## Why

- **These folders hold copies or other projects' code.** `build` and `dist` hold build output, often a copy of the
  package's own tests. `venv` holds installed packages, along with those packages' tests. A test found there either
  runs twice or is not the team's own test.
- **It matches what pytest collects.** pytest's default `norecursedirs` already skips `build`, `dist` and `venv`. A
  walk that plans a run pytest will not collect gives a leg that runs nothing.
- **No team keeps tests there.** No tracked path on develop-2.x sits under a folder with one of those names.

## Option not taken

- **Revert to the old list.** The walk would go on planning legs inside build output and virtualenvs that pytest
  skips, and a run could count a copied or installed test as the team's own.
