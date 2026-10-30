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
