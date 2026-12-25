# 2040: a request ends on the remote

- **Status:** accepted. Orc orders the build; the lane that owns the landing tool builds and proves it.
- **Date:** 2026-12-25
- **Who decided:** Bob, through creator #7646, clarified in #7669 and #7676, who asked each Dan version to correct
  its own design and implementation now and to use the exact sequence. Creator set the zone ref names (#7676). The
  designer wrote it into the spec.

## What changed in the spec

- **SPEC v5.5 §30, new.** A request lands in its zone when its zone's tests pass on a zone commit that holds it, that
  commit is pushed to the team's remote (`[land] zone_remote`), and the remote's SHA is read back equal. Only then is
  all of its local data removed: the folder, its agent copies, build output, scratch, private caches and indexes, and
  its local branch. Nothing is set aside or backed up, and no evidence folder is kept. Its landing-record line is all
  that is left. The zone's tests start as soon as the request joins and wait for nothing else. Zone refs are
  `zone/2.x/<zone>` on `codedaptive/dan`. A push is never forced, and a non-fast-forward goes to a
  new, never-moved checkpoint ref. Unique work that never landed is pushed to a checkpoint ref before its folder goes.
  One end-to-end test proves the order, recovery from a failed push, and that no residue is left.
- **§5 step 3.** The join pushes nothing. The push comes after the zone's tests.
- **§5 step 4.** The join removes nothing. This replaces the removal at join (creator #35013; Dan 1.x ADR 0158).
- **§6 steps 3 and 4.** A failed zone test is fixed by a new work order cut from the zone, and the old lead's folder
  is not reused. A pass pushes the zone commit.
- **§7 step 1 and §9 step 3.** A joined folder waits for its zone landing and never holds a zone's move.
- **§28 steps 2, 3 and 8.** The clean and removal come at zone landing or retirement. The gate does not list a joined
  folder that is waiting for its landing. §30 is built in 2.x itself, not ported from 1.x.

## Why

- **Bob's words.** "Run zone tests, push the passing zone commit to GitHub, verify remote SHA, then immediately close
  and remove ALL local work-order data … No early folder removal at join … No force pushes … After replays use fresh
  immutable checkpoint refs for conflicting tips … never overwrite history."
- **The remote is the backup.** Removing the folder at join left the joined work only in the local zone branch, and
  the earlier keep rules left folders and copies on disk as a local backup. With the zone commit on the remote and its
  SHA read back, nothing local is needed, so nothing local is kept.
- **Rewritten zones need somewhere to go.** A publish moves each zone onto the new origin, so the next zone tip is not
  a descendant of the one already pushed. A forced push would overwrite history, so a checkpoint ref carries it.

## Choices the designer made where the order left room

- **The remote's setting** is a manifest key, creator's to set as team setup. Until it is set, joined folders stay and
  the gap is reported, because the work must not be removed before it is on the remote.
- **The checkpoint ref's name,** `checkpoint/2.x/<zone>/<UTC time>-<12-character SHA>`, follows creator's `zone/2.x/`
  pattern and holds until the canonical naming decision.
- **The landing-record line stays.** It is the team's record of what landed, not work-order data on disk, and it names
  the remote ref and SHA that prove the landing.
- **The Ting overlay goes with the folder,** removed by Dan's folder removal. No seat runs `ccting uninit` or `make
  tingclean` by hand, which creator #6581 still forbids.
- **A joined folder counts as joined, not open,** so it never holds a zone's move after a publish.

## Amendment 1 (2026-12-25): replay refs after a publication

- **Who decided:** creator #7989, answering the canonical-branch question (#52398) with option (b): "preserve
  canonical history and already verified checkpoint. Future replays use fresh zone-replay/2.x/<zone>/<published-base-SHA>
  per publication with subsequent fast-forward updates. Read back exact tested SHA. No force or remote deletion. No
  live cutover."
- **What changed in the spec:** SPEC v5.5 §30 step 2. Between publications a zone's landings fast-forward
  `zone/2.x/<zone>`. After a publication the canonical ref and the checkpoints already read back stay, and the
  zone's landings go to `zone-replay/2.x/<zone>/<published base SHA>`, created by the first landing and fast-forwarded
  by each later one until the next publication. Step 5 and the proof follow. No remote ref is deleted.
- **Why:** a checkpoint ref per landing after every publication would leave one immovable ref per landing. One replay
  ref per publication keeps each zone's history after a publication on one fast-forward line, and the published base
  in its name says which publication it follows.
- **Choices the designer made:** the SHA in the name is the full 40-character `develop-2.x` commit the zone was moved
  onto. A non-fast-forward that is not a publication, such as a fold or a replay within one publication, still goes
  to a new checkpoint ref, as does unique work of a retired folder.

## Amendment 2 (2026-12-25): a join does not wait for a running ZIT

- **Who decided:** the designer, from §30 step 1 (Bob via creator #7669: "Unit pass -> immediately commit into
  zone"; #7646: "Any obstacle to landing is priority one"), on Kong's question (#8574) with Orc's and Kong's
  recommendation (Orc #8578).
- **What changed in the spec:** SPEC v5.5 §5 G3 no longer makes a join wait while its zone runs ZITs, and §6 step 2
  no longer says no request joins during a run. A run tests the commit it started on; when it ends and the zone has
  moved, the next run starts at once on the newest commit. The join still excludes folds, squashes, moves and other
  joins of its zone; only the ZIT run no longer holds it off. The partner-join lock passage and the old-base bullet
  follow.
- **Why:** G3's wait put a whole ZIT run between a passing request and its zone, which is the obstacle §30 makes
  priority one. Nothing is lost by joining during a run: §30 pushes only the commit the run tested, and the next run
  tests the new tip.
- **Choices the designer made:** how the landing tool divides its ZIT lock so a run no longer holds off a join is
  the tool's to choose and record in its commit; the spec fixes only what may wait for what.
