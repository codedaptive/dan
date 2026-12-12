# 0144: a zone's interface promises live in its SPEC, and Ting generates the public surface

- **Status:** accepted, not built (the interface diff waits for Ting's `ccting interface`)
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #32263: "one written document per repo. A zone's interface promises (what a
  call guarantees, refuses, and what other zones may rely on) are sections of its SPEC; there are no hand-written
  INTERFACE files. The public surface (names and signatures) is generated from the code by Ting."
- **Already done on creator's side:** catalog `285a498a` updates the roles.
- **Done in this change:** the two hand-written INTERFACE files are merged into their SPECs, word for word, under a
  section "Interface: what other zones may rely on":
  - `zone/docs/INTERFACE.md` into `zone/docs/SPEC.md`;
  - `v2/codeteam2/deck/INTERFACE.md` into a new `v2/codeteam2/deck/SPEC.md`.

## What changed in the spec
- **SPEC v5.5 §26 step 2:**
  - the docs seat writes the SPEC files, the README and the examples, and no INTERFACE file;
  - "One written document per zone: the SPEC": interface promises are SPEC sections; the public surface is generated
    from the code, by `ccting interface` once it ships, and until then by `scripts/interface_extract.py` into
    `docs/interfaces/<lane>.md`;
  - its walls drop `INTERFACE*`.
- **SPEC v5.5 §26 step 6:** the zone guard still refuses a request folder's write to `SPEC*` or `INTERFACE*`, so no
  hand-written INTERFACE file comes back. Only the docs seat and the designer write a SPEC file.
- **SPEC v5.5 §26 step 9, new: the interface diff, once `ccting interface` ships.** The landing runs Ting's interface
  diff per squash, against its parent.
  - Empty: it skips the zone's interface tests and Kong's interface check for that squash.
  - Not empty: it passes the changed items to Jin, which picks the interface tests that reach them, and to the docs
    seat, which brings the SPEC's interface sections in line.

  Until then, the landing runs both as today. The old step 9, "Done when", is step 10.
- **SPEC v5.5 §4 step 6:** names the SPEC and README only, and drops "INTERFACE.md wording owed to another lane".

## Why
Two hand-written documents per zone drift apart, and the names and signatures in a hand-written INTERFACE file drift
from the code. The promises a zone makes are design, so they belong in its SPEC. The names and signatures are facts of
the code, so the code index generates them. With a generated surface, the landing can tell from a diff whether a
squash changed anything another zone can call. When it did not, the interface tests and the interface check have
nothing to find, so they are skipped.

## Settled the same day
- **"SPEC and README only".** Bob, through creator #32343: "SPEC and README" was his shorthand for the whole docs set.
  The docs seat keeps writing the examples, the ADR status lines (§26 step 4), `llms.txt`, `AI_START_HERE` and every
  other doc file it writes today. Only the hand-written INTERFACE files are gone. §26 step 2's job and walls say so.

## Not settled
- **The code that still names INTERFACE files** is the zones' to change, on work orders the orchestrator cuts: for
  example `zone/zone_tool/cmd_init_docs.py:5`, which makes an `INTERFACE.md` for a new zone, and the docs pass in
  `bin/land_v55/core/docs_pass/`.
- **Added 2026-12-12** (land #32796, Orc-Dan #32800). One leftover: §18's note on where a zone's reference docs live
  still said the docs stamp treats a file as a zone's "SPEC or INTERFACE". It now names the SPEC only, since there is
  no INTERFACE file for the stamp to cover.
