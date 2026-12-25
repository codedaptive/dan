# 0258: A folder whose git dir is gone is removed only when its files match a tip

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** Orc-Dan (#52404) and the designer (#52406, #52408), on Coord-land #52402
  (folder-remove-dead-gitfile).

## What changed in the spec

SPEC v5.5 §32 step 3 gains a paragraph under the removal rule, "A folder whose git dir is gone":
- Every file is compared with the request's branch tip or its `refs/wuji/dropped/` tip, leaving out generated cache,
  `.jin` and `.ccting`.
- When all match, the folder goes after the live-reader refusal. The retired record says the findings are unreadable
  and copies the carried FAIL and security-held rows.
- Otherwise the folder is kept, with the paths named and one fault line to the zone's coordinator.

## Why

- **The findings are already lost.** A request's review findings live only in the guard file inside its git dir
  (zone/guard_paths.py:7), and land keeps only carried FAIL rows and security-held rows. Keeping the folder for ever
  serves no reader, and Bob's 12-25 directive asks for no local residue.
- **Unsaved source is not lost.** §32 step 3 already says a removal never discards unsaved work. With no git dir,
  comparing with a saved tip is the only way left to know.
- **No commit from Dan.** Writing history is Wuji's. A Wuji verb that captures such files under
  `refs/wuji/dropped/` is on the designer's next-review list. Until it exists, such a folder is kept.

## Options not taken

- **Keep every such folder.** That breaks the no-residue directive and protects nothing the comparison does not.
- **Remove without comparing** (Orc-Dan #52404 as first sent). That could discard a lead's unsaved edits.
