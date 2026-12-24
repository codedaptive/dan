# 0200: No set end under a working lead

- **Status:** accepted, not built. Land builds it as Orc-Dan orders it.
- **Date:** 2026-12-23
- **Who decided:** the designer, on creator's bug report #45564 from Jin #24400. Creator's report allowed either
  keeping the pin or refusing before any change. The designer chose refusal.

## What changed in the spec

SPEC v5.5 §17 step 8 gains "No end under a working lead":
- Before `set --end`, or a renaming that drops a zone, changes anything, it checks each request it would release.
- When one of them has a live lead, it refuses with exit 5 and moves nothing, naming each such request and folder.
- A request has a live lead when a process has its working folder in the request's folder. This is §29 step 2's
  test for agent copies.
- Running the command again after those leads hand back ends the set. A set with no live lead under it ends as
  before.

## Why

- **The bug.** At Jin on 12-23, 14:41, `set --end attempt-counts` replayed the request attempt-counts-carry-r2
  (409bc966 to 83050e00, on 900a490b) and dropped its pin to `cli/wo-cli-attempt-counts-r2` while its lead was still
  working. The lead's severity-one round was lost.
- **Why refusal, not keeping the pin.** §17 step 2 allows a partner merge only from a named set. A request left
  pinned after its set ends would hold a partner merge no set names. Refusing keeps both rules: no lead loses its
  ground, and no merge outlives its set.
- **The pattern already exists.** Step 8's release already refuses with exit 5 while a folder is still held (ADR
  0170). A working lead is one more case of the same thing.

## Tests

Land's order carries one test for each path:
- a refusal before any change while a named request has a live lead;
- the normal end with no live lead;
- the end succeeding once the lead has handed back.
