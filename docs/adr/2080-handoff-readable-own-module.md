# 2080. handoff_readable lives in its own module

- Date: 2026-12-28
- Decided by: shared (set handoff-readable-split, shared ozzukkru and runtime vkxzmkor), recorded by Designer-Dan2x on
  Orc-Dan2x #18771.

## What changed in the spec

herdr-core §10.8.3: `handoff_readable` is in `dan.program.handoff_readable` (`lib/dan/program/handoff_readable.py`),
no longer in `dan.program.verb_access`, and `verb_access` does not re-export it.

## Why

The small-files rule puts one public symbol in a file. It shared `verb_access.py` only because shared's walls did
not yet grant the new file (fix-forward on lypozxvo).
