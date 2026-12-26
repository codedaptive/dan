# 0279: an unreadable record's owner, the rolling fault hour, and an unplaced crate keeps the placed zones

- **Status:** accepted. Items 1 and 2 describe shared's Chose lines (#56245); item 3 is being built by shared's
  ff-unplaced-crate-keeps-placed.
- **Date:** 2026-12-26
- **Who decided:** the designer, on Orc-Dan #56249 (shared #56245); item 3 is option (a), already decided (fact b94cbdb1).

## What changed in the spec

1. **SPEC v5.5 §29 step 3, unreadable record.** The record's owner is the zone that its `wo/<zone>/<stem>` folder
   names. With no such folder there is no owner, and land's NOTE goes to the orchestrator.
2. **SPEC v5.5 §28 step 5, "twice in an hour".** A rolling 60-minute window, keyed on the reason word, mailed to the
   owning orchestrator, with the owner taken from the team mapping.
3. **zone/docs/SPEC.md, G7's commands.** A changed crate that no zone holds no longer sends a `Cargo.lock` to every
   zone. It adds no zone, and the lock still reaches the zones of the crates that are placed.

## Why

1 and 2 fill gaps the spec left open, and shared's picks are the plain reading. For 3, running every zone because of
one unplaced crate cost a full run and caught nothing that the placed crates' zones did not already cover.
