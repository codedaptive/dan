# 0047: A G7 error naming a missing item sends back the squash that removed it

- **Date:** 2026-12-02
- **Who decided:** creator's mail watch, acting for creator while Bob is away. It ordered the change as a required
  correctness fix (#23616), through Orc-Codeteam-jj #23618. Bob has not ruled on it:
  - it carries out what SPEC v5.5 §8 step 3 already says, that the squash whose diff caused the failure goes back,
    in a case the tracing missed (Orc-Codeteam-jj #23696, on Kong #23694);
  - it is on Bob's review list to confirm or narrow, and nothing waits on it.

  Written into the spec by Designer-CodeteamJJ. Land builds it as `g7-removed-name`.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §8 step 3 gains a bullet, "A failure that names a missing item".
  - It covers a compile or import error naming an item that cannot be found, for example Rust's E0425, E0433, E0412
    or E0599, or Python's `cannot import name <X>` or `has no attribute <X>`.
  - The item's name is matched, as a whole word, against the lines each batch squash's diff removes. Each squash that
    matches goes back to its zone, whichever zone owns the file that failed.
  - Only a failure that matches no squash is routed as before: by the owner of the failing file, or by the failing
    path when that zone has no squash in the batch.
- **Why:**
  - At htao, G7 failed with E0425 at `crates/cli/src/check/settle_rule.rs:46`: "cannot find function
    `run_clippy_with_config_files_as` in crate `engines`". The batch's only squash, engines', had removed that
    function. cli had no squash in the batch, so the tracing matched the failing path against each squash's changed
    lines and answered "no squash in the landing changes a line on its path": the removed function is not on the
    integration tree, so it is on no path read from there. Nothing went back, and a develop that did not compile was published at 3c3fb8b6 (htao #2732, #2736).
  - Bob's rule for tracing (V55-BATCH-1) says the history tells you which squash holds the diff that caused the
    problem. An error that names the very item a squash removed is that diff, read from the record with nothing run
    again.
- **Not chosen:**
  - Blaming by the failing file's owner first. That would send back cli, or send nothing back when cli has no squash,
    while the cause stayed in the batch.
  - Matching only a removed definition, and ignoring a removed line that merely mentions the name. That depends on each
    language, and it misses an item that was moved or renamed. A squash wrongly sent back costs one rework. A develop
    that does not compile costs every team that runs it.
