# 2076. Idle and halt zone-clean use Land's clean environment

- Date: 2026-12-28
- Decided by: Designer-Dan2x, on Coord-loop #18360 (loop ff-trial-f7, Kong sev 3)

## What changed in the spec

SPEC-v2-idle-2026-11-28 §1 item 3: the idle lane's zone-clean, and halt's, run in Land's clean environment
(`clean_make_env`), which drops `MAKEFILES` and `CODETEAM_HOME`. It no longer keeps `CODETEAM_HOME`.

## Why

The idle spec asked the loop to set `CODETEAM_HOME` again after `clean_make_env` dropped it, while zone/docs/SPEC.md
and SPEC-branch-flow-v5.5 say Land's clean drops both. Behaviour is the same either way, because zone.mk derives its
home from `-f`. One environment for every clean removes the duplicated expression and the disagreement.
