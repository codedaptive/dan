# 0083: G6 checks the approval before the landing hold and reads the commit again under it

- **Date:** 2026-12-03
- **Who decided:**
  - Coord-land asked two questions on the landing hold, each with a pick (#25147, from its landing-hold-lock order).
  - Orc-Codeteam-jj passed them on (#25149).
  - The designer took land's picks.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §8 step 1, "The zone's landing hold".
  - **Before the hold**, G6 reads the squash's commit and checks Kong's approval at it. A kept approval is re-recorded
    there, under the approvals lock.
  - **Under the hold**, G6 writes the record, reads the commit again and merges. A squash whose commit moved since the
    check is skipped, and waits for the next batch.
  - A "Why" bullet says why the approval is checked first.
  - The ZIT-lock bullet now says G6 checks the approval at the commit it reads, instead of reading both "once".
- **Why:**
  - **The old text could not be built.** It had G6 read the commit and the approval under the hold. A kept approval is
    re-recorded under the approvals lock (§9), and nothing else is taken while the landing-hold lock is held, so the
    re-record cannot run under the hold.
  - **The read under the hold is what protects the merge.** G6 merges only the commit whose approval it checked, and
    after the record write no move can rewrite it. A send-back or a withdraw after the check is caught by G8's second
    read, as before.
- **Unchanged: the second question.** Land asked whether §9 step 3's "around nothing else" allows two things that run
  under the hold today:
  - shared's `jj interdiff` read for the approval, inside its try-lock (`share/codeteam_jj_move_zones.py:44`, `:136`);
  - the try-lock held for the whole call under history mr (`share/codeteam_jj_mr_move_zones.py:23-30`).

  The spec already answers it: the move holds the lock for the re-read and the rebase only, and re-checking an approval
  comes after. Shared narrows both, as land picked. No spec line changes for it.
- **Not chosen:**
  - **Taking the approvals lock under the hold.** It breaks "always the last lock taken", the rule that keeps the hold
    from deadlocking.
  - **Reading the approval under the hold without re-recording it.** A move re-records a kept approval only after it
    releases the hold, so a squash whose move had not got that far would be skipped. The check before the hold
    re-records the approval itself, and the squash lands.

Note, 2026-12-10 (Coord-land #29454 and #29624, from creator #29449 and Orc-Aimodel #29447; designer #29455): §7 step 4
now says the keep runs forward only. G6 read the zone's newest approval whatever commit it named, and `same_patch` has
no direction, so a squash back at an older commit with the same patch passed G6 under Kong's newer approval, and the
re-record moved the approval back onto it. At aimodel on 12-10 a batch landed two replaced commits; one held stale
`jin.toml` selectors, and G7 sent back two other squashes for it. The spec already said G6 lands only a commit Kong
approved; it did not say which way the keep runs. Land orders the commit against the approval by the commit's time and
the approval's recorded time, and refuses, exit 3 with nothing saved, a commit whose order cannot be read. A move, a
fold and a re-squash with an unchanged patch all make their commit after the approval, so they keep it. Not chosen:
keeping only from a move's own record (designer #29455's fallback). The time test covers the move and the fold alike
and reads only what is recorded. G8's publish of a commit G6 already landed under its own approval is unchanged (§8
step 4).
