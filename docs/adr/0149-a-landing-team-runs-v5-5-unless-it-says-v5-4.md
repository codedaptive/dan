# 0149: a landing team runs v5.5 unless its manifest says v5.4

- **Status:** accepted. Land reads it so since `0398f70ed` (2026-12-11, `bin/land_v55/core/shared/team.py:21`).
  Runtime's v55-default-true is joined on zone/runtime and not landed yet.
- **Date:** 2026-12-12
- **Who decided:** land chose it in `0398f70ed`. Runtime matched it in v55-default-true (runtime #33198). The designer
  records it here, as SPEC v5.5's own status line already says v5.5 "replaces v5.4 when it is switched on"
  (Orc-Dan #33202).

## What changed in the spec
- **SPEC v5.5 §11, new paragraph "Switching the flow on":**
  - `[land] enabled = true` turns the landing on, and a landing team runs v5.5;
  - the `[land]` key `v55` may be left out, and absent it is true;
  - only an explicit `v55` that is not the TOML boolean `true` keeps a team on v5.4;
  - with no `[land]` table, the landing is off;
  - land and runtime read the key the same way, so SPEC v5.1 §11's last `migrate` step, `[land] enabled = true`,
    now moves a team onto v5.5.

## Why
- Before this, land read a missing `v55` as true and runtime read it as false. The same manifest meant v5.5 to one
  and v5.4 to the other.
- v5.5 replaces v5.4, and a team that Dan's `init` sets up should run v5.5 with no extra key.
- No running team changes. Every manifest with `[land] enabled = true` (13 of them) already sets `v55 = true`, so the
  default changes only what a new manifest means.

## Not changed
- SPEC v5.1 is left as written. Its `migrate` order still ends with `[land] enabled = true`, and that step now gives
  v5.5.
