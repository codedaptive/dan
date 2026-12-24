# 0191: An ended folder is joined only when it carries something it owns

- **Status:** accepted. Land's ended-folders-lifecycle (59510c26e, e6cd2e54f) builds it.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #44151 Q1, from land #44150 and Kong). It reads
  Bob's §5 step 5 (creator #14925). Q2 and Q3 needed no spec change:
  - Q2: §5 step 4 already refuses a never-joined folder without `--drop`.
  - Q3: a Jin exit 3 is a §28 tool fault, never a known failure (§1 principle 8, "The exits"; §28 step 2).

## What changed in the spec

**SPEC v5.5 §5 step 5** gains two cases:
1. **An ended folder whose every commit is already carried.** A carried commit is patch-equal on its zone, on a live
   request branch or under `refs/wuji/dropped/`. Such a folder is cleaned and removed, and the record names where each
   commit is.
2. **An ended folder on a ref that is not its own, or holding work a later request replaced.** It is kept and named,
   with one NOTE to the coordinator, who joins, retires or drops it.

## Why

- **"Joined by the tool if its work is committed" assumed a fresh change.** A folder whose commits already landed, or
  were recut, has nothing left to join. Joining it again would replay work the zone holds, or fail.
- **A foreign or replaced change must not land blind.** A folder on another ref may hold work that is not this
  request's. Replaced work may conflict with its successor. The coordinator knows which, so the tool names the folder
  and leaves it.
- **The carried test is the orphan rule's** (ADR 0182), so one test decides both cases.
