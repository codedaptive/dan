# Rulings

Bob's rulings for the codeteam repo, numbered R-1, R-2, ... and never renumbered. Kept by Designer-Codeteam.

## R-1. A lane's scratchpad is its own, but nothing is pushed or committed from a clone kept there (2026-10-29)

- Question: Q-1 / Kong's K-8 on guard-scratch-clones: scratchpad clones became freely editable, and nothing after
  the guard checks zone, so an out-of-zone edit could reach exchange through one.
- Ruling: the zone guard keeps treating everything under a lane's scratchpad/ and ledger/ as the lane's own (create,
  read, build in, delete; the need came from a pre-flight clone the lane could not delete). It refuses `git push`
  and `git commit` run in a git repository under the lane's scratchpad/ or ledger/, however the command reaches it
  (`-C <path>`, a cwd inside the clone). A lane's work reaches exchange only from its worktree, through push-up.
- Why: there is no use for editing a scratch clone and pushing it back; it is only a way around the zone.
- Done by: the zone lane, in guard-scratch-clones, before it promotes. Gate: a test that a commit and a push inside a
  scratchpad clone are refused and fail against 73d769a's guard, and that rm of a scratchpad clone is allowed.
- Not taken: (b) own only when the clone's origin is not the team's repo; (c) a changed-files-in-zone check at
  push-up (left as a separate question for the older guard gaps: mixed-case paths, hard links); (d) accept the gap.

## R-2. codeteam's own messages go only to the sessions that act on them, never to `all` (2026-10-29)

- Question: Bob, 2026-10-29: every push-up, READY, integrate and promote reached every staff session; each one cost
  the designers and Kong a full turn to answer "nothing for me".
- Ruling: bin/codeteam posts nothing to `all`. On General (the record, which ready_names reads by type and text,
  not by recipient):
  - READY from `codeteam ready`: to the other deciders (deciders(t) minus the sender).
  - A lane's push-up PUSHED: to the orchestrator only (the guard and the waiting lanes are already told separately).
  - PUSHED for integration, and the discard NOTE: to the guard (to the orchestrator when the team has no guard).
  - PUSHED for main: the same, plus each managed backporter, which ships main when that PUSHED lands.
  Designers, managed or external, get no automatic message, the promote note included; they are told about their
  own requests only.
- Amended 2026-10-30 (K-12): the backporter on main's PUSHED and the external designers' promote note, as built.
- Why: v2 prompts every awake staff session with a message to `all` (scheduler.py:570), which decision 11 ruled out:
  "with prompts, a broadcast would interrupt everyone; v2 delivers to one session".
- Done by: the cli lane (bin/codeteam:2321, 2445, 2512, 2564, 2601). Gate: a test that each of these posts names
  its recipients and none names `all`, failing against the current bin/codeteam, and that require_ready still finds
  the READYs.
- Not taken: changing v2 to hold every `all` unprompted (it would still keep the broadcasts and hide them).
