# 0183: G7 runs the Cargo reach's integration groups, and a lead's agent copy is cleaned only when idle

- **Status:** accepted.
  - Land's g7-cargo-pin-tests (7bee09430) joins the Cargo reach into G7's steps and runs integration only.
  - Land's clean-gate keeps a busy or unsaved agent copy, as built.
  - Running the reached crates' unit groups waits on Bob's Q-dan-dependent-units-3.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43476, from land #43473). It amends a line of the
  designer's ADR 0180.

## What changed in the spec

1. **SPEC v5.5 §8 step 2.** A `Cargo.lock` reach runs the reached crates' integration group at G7. ADR 0180 said
   "unit and integration". Their unit groups are with Bob. Until he answers, the landing record names each reached
   crate that has no integration test as compiled only.
2. **zone/docs/SPEC.md, G7's integration steps.** They use the zones unjoined, joined with the reach of a changed
   `Cargo.lock` or workspace `Cargo.toml`, so dependent crates get their integration steps.
3. **SPEC v5.5 §29 step 2.** A lead's agent copy is cleaned and removed only when no process has its working folder
   there, it has no unsaved files, and every commit in it is carried. Otherwise it is kept and named. A kept copy does
   not hold the gate, because no record links it to a request.

## Why

- **Rule 11 is Bob's.** It says "a RIT should not have to run ZIT, and ZIT should not have to run ZUTs". ADR 0180's
  "unit and integration", taken from creator #43212, would make G7 run unit groups. That is a conflict between a
  request and a rule, and product.md sends it to Bob. Bob's Q-dan-dependent-units-3 already asks whether the zones a
  change reaches have their unit tests run, and where. So that part waits on his answer.
- **Never silent meanwhile.** Tao's dd714f12 ran a compile only, with no word about it. A reached crate with no
  integration test is now named in the landing record, so the gap shows.
- **The join is what makes the reach run.** The reach found the dependent crates, but G7's steps were built from the
  zones without it, so dependents got no steps. Joining the reach into the step zones is what §8 step 2 meant.
- **Agent copies.** The copy's working folder may still belong to a running process, and the copy may hold unsaved
  work or commits not carried elsewhere. Removing it then would lose work (rule 1). The gate in §29 step 3 reads
  request records, and nothing ties a copy to one, so a kept copy cannot be put in that list.
