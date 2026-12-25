# 2044: the Director's reports

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** Bob, live in Dan 1.x as hotfix `ae9be9f66` ("Allow Directors to file Moot reports with a private
  Markdown fallback"); carried into Dan 2.x by creator #9050. The designer wrote it into the spec.

## What changed in the spec

- **herdr-core §14, new.** The Director files each requested report in MOOT first and reads it back. It writes a
  Markdown file in its own ledger only during a MOOT outage or after a failed write, through
  `codeteam2 say ... REPORT`. The guard lets through only those two writes. The role text carries the rule through
  regeneration, new seats and upgrades.

## Why

- A Director that may keep no files cannot hand Bob a report that outlives its conversation. MOOT is the team's memory,
  so the report goes there first, and the read-back proves it landed.
- The fallback keeps a report from being lost when MOOT is down. It writes only into the Director's own ledger,
  as a new file read back, so it cannot overwrite or reach anything else.
- Dan 2.x had none of this: no `REPORT` kind, no Director exception in the guard, and no Director role template of
  its own. Writing it down makes it the port's target.

## Options not taken

- **The Markdown file always, MOOT never.** Reports would then live only on one Mac's disk, outside the team's memory.
