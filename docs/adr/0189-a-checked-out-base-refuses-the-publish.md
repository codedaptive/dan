# 0189: A checked-out base with changes it cannot carry refuses the publish

- **Status:** accepted. Land's publish-checkout-sync (d83edf3f4) builds it. One row changes: an untracked file
  refuses only at a path the new base adds. Three things are kept apart:
  - **Dan's own normal and batch publish (§9 step 8).** It refuses before the move, as above. A clean checked-out base
    is then put on the new commit right after the move, and checked against that commit, not against HEAD. That
    follow is the designer's reading of §9 step 8's existing "a clean one moves with the publish", answering land
    #44480 and Orc-Dan #44483. It is not a ruling by Bob. Creator has raised it to Bob (creator #44489). Until he
    rules it stays as built, with tests for deleted paths and for an interrupted follow before it promotes.
  - **Wuji-native sync.** This is `ccwuji publish` updating a checked-out base itself, and it is separate. It waits
    for Bob through Wuji.
  - **The direct `ccwuji publish-hotfix`.** Nothing here changes it, and nothing here authorizes a change to it
    (creator #44489). Land only checks a stale checkout at `accept-positions`.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Coord-land #44018 and Kong's sev 1). Orc-Dan picked the
  refusal when it ordered publish-checkout-sync, from creator's ask: "syncs … or refuses and names the checkout". It
  narrows how ADR 0119 reads §9 step 8, "a dirty checkout stays where it is and gets one NOTE".

## What changed in the spec

1. **SPEC v5.5 §9 step 8.** A dirty checkout on a detached head still stays, with one NOTE. Before the move, the
   publish refuses, exit 5 with nothing moved, naming the checkout, when a worktree that has the base branch itself
   checked out holds a change the move cannot carry. Such a change is a tracked change, staged or unstaged, or an
   untracked file at a path the new base adds. Other untracked files move with it. The refusal holds only that
   publish, and it is a §28 tool fault with one fault line.
2. **zone/docs/SPEC.md, the publish.** The same check runs at `gate.publish`, before `history.publish`, for the normal
   and the batch publish. `accept-positions` refuses a checkout that a hotfix move left stale. The NOTE lines hold
   only for a detached checkout.

## Why

- **The NOTE was for a detached checkout.** A detached checkout left behind is merely behind. A worktree with the base
  branch checked out is different: when the branch moves under it, its index and worktree stay on the old tree, and
  it shows the inverse diff as staged. This happened on dan-1x (develop-1.x 48a88627f to 69df8ef3a) and on the live
  main (a296b6486 to e2da0c0ef), and both were mended by hand. One commit of that staged state publishes a revert,
  which is the loss rule 1 forbids. So a NOTE is too weak there.
- **Why untracked files are narrowed.** An untracked file at a path the base does not touch is carried by the move as
  it stands. Refusing on it would stop every publish over a scratch file. One at a path the new base adds would be
  overwritten or block the checkout, so it refuses.
- **Holding one publish is not a stop.** Joins, squashes, cuts and other landings go on (§28), and the checkout's
  owner clears it.
