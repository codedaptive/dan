# 0100: A returned squash takes the fold, and a receipt-only difference is no failure

Date: 2026-12-08. Decided by Bob (creator #26919 item A, a fast pass through the freeze, from tessera #26853); the
spec line was asked for by Coord-land #26938 and written by Designer-CodeteamJJ.

## What changed in the spec

- **§9 step 3, the fold, "Into a squash that is out".** When the zone's squash that is out is the oldest conflicted
  commit, the fold's destination is the squash, not the tip: `jj squash --from '<squash>..<tip>' --into <squash>`.
  The squash keeps its change ID, message, record, `--fixes` and set membership. The zone then squashes again as a
  rework, and Kong reviews only what changed. This holds only for a squash whose approval does not stand at its commit.
  A squash with a standing approval is refused as before (exit 5). The usual exit 3 for open request folders, and the
  ZIT lock and landing hold, apply as for every zone fold.
- **§9 step 3, the fold, "Nothing that lands changes".** A folded tip that differs from the old tip only in jin
  receipt files is not a failure: the fold names them and exits 0.

## Why

- A move left a sent-back squash conflicted, and its lead resolved the conflict in a commit above it. Then `squash`
  refused (exit 2, fold the conflicted commit first), and `fold` refused (exit 5, the squash out is among the commits
  it would rewrite). Only `squash-withdraw` was left, which loses the change ID, Kong's approval record and the set's
  reference (tessera #26853). Bob's done condition is that a returned squash's conflict resolves and squashes again
  under its own change ID, keeping its set membership.
- In the same case, the fold exited 1 over 10 old jin receipt files and still left the zone on the folded commit. Bob's
  done condition is that the exit code says what the fold did.

## Readings that are mine

- **Only a squash with no standing approval.** G6 takes only approved squashes. A fold that rewrites an approved
  squash while a landing could take it would leave two copies of one change, the 12-03 break (ADR 0076). A sent-back
  squash, or one whose move voided its approval, has no approval to race.
- **The approval rule is unchanged.** The fold is an edit. As §7 step 4 says, an edited squash needs a new approval,
  reviewed by `jj interdiff`.

The step goes with jj, as the fold does (ADR 0095): under ccwuji a conflicted move makes no commit. The freeze limit
(creator #25410 (4)) holds: G4 still runs on the moved zone before its squash (Stage 3 step 5), and Kong still reviews
the rework.
