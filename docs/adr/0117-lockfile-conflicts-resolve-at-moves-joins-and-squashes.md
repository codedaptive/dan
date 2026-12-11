# 0117. A lockfile-only conflict resolves at moves, joins and squashes

Date: 2026-12-10

Decided by: creator #30103, REQUIRED, from team xiu (Orc-Xiu #159, #30099). Ordered by Orc-Codeteam-jj as land's
lockfile-conflict-moves; the spec line was asked for in Orc-Codeteam-jj #30113. Written by Designer-CodeteamJJ.

## What changed in the spec

SPEC v5.5 §20 step 3 gains "At a move, a join or a squash". The lockfile rule of §8 step 1 now holds at three more
steps: a zone's move after a publish, a join and a squash.

When one of those steps conflicts only in a lockfile the build writes (`Cargo.lock`, `Package.resolved`), it:

- takes the base's lockfile;
- lets the build resolve the zone's manifests onto it (`cargo metadata --offline`);
- commits the result as the resolution.

If the resolve fails, the step stops as before. Any other conflict stops as before.

## Why

At xiu every lane that adds a dependency writes `Cargo.lock`. After the first landing, every other zone's move
conflicted in it and paused, and no seat verb could resume a paused move: creator rebuilt two zones by hand in one
day. §8 step 1 already says that cargo regenerates `Cargo.lock` and nobody edits it by hand. The same file at a move
is the same build output.

No check is skipped. The resolved lockfile is tested by the zone's next ZIT run, by G1 at a join and by G4 before the
next squash. A moved squash whose lockfile changed is approved again under §7 step 4.

## Not chosen

- **Leaving the conflict to the coordinator.** The coordinator has no verb for a paused move, and the right answer is
  always the same one.
- **Keeping the zone's lockfile.** It was written against the old base, so cargo would rewrite it at the next build
  anyway.

## Does it need Bob?

No. Creator marked it REQUIRED.
