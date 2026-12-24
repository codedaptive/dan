# 0155: an absent v55 follows enabled

- **Status:** accepted. Built on zone/shared (`dan.manifest.landing.land_v55`, `0dc5b5f61`). Its keep of v5.4 on an
  explicit non-true `v55` is superseded by ADR 0172: v5.4 landing no longer exists, and `v55 = false` is refused when
  the manifest loads.
- **Date:** 2026-12-14
- **Who decided:** the designer, closing a gap Kong found on shared's squash (shared #34535, Orc-Dan #34538). This
  makes ADR 0149 plain; it decides nothing new.

## What changed in the spec
- **SPEC v5.5 §11, "Switching the flow on":** ADR 0149's "absent, it is true" now reads: when `v55` is absent, it
  takes `enabled`'s value.
  - A landing team (`enabled = true`) runs v5.5.
  - A `[land]` table with neither key has the landing off, so it runs neither flow, just as a manifest with no
    `[land]` table does.
  - The shared reader is named: `dan.manifest.landing.land_v55`.

## Why
- §11 said nothing about a `[land]` table with neither `v55` nor `enabled`. Read literally, "absent, it is true" put
  such a team on v5.5. The code reads it as not v5.5: `land.get("v55", land.get("enabled") is True) is True`.
- The two answers differ only for a team whose landing is off, and such a team runs no flow either way. ADR 0149 was
  written for landing teams, so the code's reading is what it meant. The spec now says so.
