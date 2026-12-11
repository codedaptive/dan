# 0094: A G7 failure traced to no squash, on a ccwuji team

Date: 2026-12-07. Decided by Bob (creator #26182, answering Q-ccwuji-offpath); written by Designer-CodeteamJJ.

## What changed in the spec

SPEC v5.5 §11, under "A team whose history is `ccwuji`":
- **What a publish runs** gains "A G7 failure traced to no squash". When §8 step 3 finds no squash's changed lines on
  a failing path, the landing script runs the failing checks on the base as it stands, answering each from ccjin's
  receipts for that commit where they exist.
  1. They fail on the base too: the script records `g7-no-new-failure`, the batch publishes, and a fix order goes to
     the failing code's zone (rule 13 stands).
  2. One passes on the base: the script reruns those checks with one squash taken out at a time, sends back the squash
     whose removal makes them pass, and the rest lands again, runs G7 and publishes on that run's record.
  3. No one squash's removal makes them pass: nothing in the batch publishes, and the orchestrator gets the failure
     with each run's record.
- **The evidence rule:** publish accepts `g7-no-new-failure` as well. `hotfix-tested` moves to Wuji's own hotfix rule
  (`--require-hotfix`).
- **The evidence it records** gains `g7-no-new-failure`.
- The "What waits for Bob" bullet, with ADR 0093's default of holding the batch for the next one, is gone.
- A pointer is added at the end of §8 step 3's bullet on failures in code whose zone has no squash.

## Why

Bob rejected both options (holding the batch, or publishing on a named failure). In his words: every publish carries
proof that it adds no failure to main, a new break is never published, and nothing waits behind a failure the batch
did not cause. The base check is cheap, since ccjin answers it from receipts where the base's files are unchanged. The
run with one squash out at a time happens only when the record names no squash and the base passes, so the earlier "no
binary search" rule (Bob, 11-17, creator #4702) still governs every failure the record can trace.

The hotfix change is a fix to ADR 0093, not a new decision. Wuji publishes a hotfix with `ccwuji publish-hotfix` under
a separate `hotfix` rule (Wuji SPEC-land 10 and 11, ADR 0048 there), not under the publish rule.

## My readings, not Bob's words

- **A set comes out whole** in the one-out runs, since a set lands and goes back whole (§17).
- **The rest of the batch** may still fail checks that also fail on the base. It then publishes on
  `g7-no-new-failure`, by step 1 applied to its own run.
- **Step 3 (no single squash).** Bob's answer does not cover it. Nothing publishes, from his "a new break is never
  published", and the orchestrator routes the failure from the records, as found work.

The freeze limit (creator #25410 (4)) holds. A batch that adds a failure never publishes, where today's jj rule lets
the whole batch through. The one publish with a failing check, step 1's, is Bob's call, and its failures are the
base's own.

Later, on 12-08 (Coord-land #27048, from Kong's severity 1 on g7-fail-base-fixes): a fail that names no failure.
§11 now says that a G7 fail whose record names no failing check (no failures recorded, or an empty list) is refused,
exit 2, before any base run, and the landing waits for G7 to run again. Read literally, step 1 took the empty list as
a subset of the base's failures and published it with no proof. That is my reading, and it keeps the freeze limit:
no publish goes out without a record of what failed. Coord-land #27088 added that the refusal holds even when the
verdict traces a failure to a squash, since a send-back rests on G7's recorded failures too. The refusal is for ccwuji
only, and jj's path is unchanged until jj goes.

Note, 2026-12-09 (Coord-land #28255): a failure that names no file and no missing item can come in the same verdict
as one that sends a squash back. Land routes such failures through the base run when no member is traced. Beside a
send-back, though, there is no base run, so they were filed nowhere, and were lost when nothing was left to land
again. The spec now has the rest's G7 rerun route any it meets again, and files each to orc once: when the rest's
landing publishes, or with the send-back when nothing publishes. Filing adds a record and lets nothing through, so
the freeze limit holds.
