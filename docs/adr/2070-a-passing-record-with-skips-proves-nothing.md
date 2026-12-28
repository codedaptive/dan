# 2070: A passing test record with skipped tests proves nothing

Date: 2026-12-28. Decided by: the designer (Coord-zonetool #15951, answered #15952; #16208); built by zonetool.
Recorded by the designer.

## What changed

- A zone test record stores `skipped`, the count of skipped tests: pytest's `N skipped`, and vitest's skipped count
  on its `Tests` line. Cargo's `N ignored` is not counted: `#[ignore]` is fixed in the source and says nothing about a
  given run.
- A passing record (`PASS` or `NO TESTS`) with `skipped` above 0 is treated as absent by `zone-tool covered`,
  `commit-record` and the cached-run answer. It never answers a cached run, never covers a change and never proves a
  commit, so those commands now exit as they would with no record.
- Each commit-log line gains a `skipped` field.
- A commit-log line written before this change has no `skipped` field and is read as 0. A skipped pass logged before
  the change lands therefore still proves its commit. This is accepted: every run afterwards writes the field, so the
  gap closes on its own. Reading each line's record file to check would discard the cached evidence of every request
  in flight.

## Why

A skip often depends on the machine, such as a missing tool or a `skipIf`. A run that skipped tests did not prove
what a full run proves, so it must not stand in for one. The one-time gap for old lines costs less than rerunning
every request's checks.
