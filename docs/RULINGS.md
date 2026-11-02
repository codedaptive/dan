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

## R-3. Push-up refuses a lane's change to any file outside its walls (2026-11-02)

- Question: Q-2, left open by R-1 (option c): the zone guard cannot close every route an out-of-zone edit can take
  to exchange: commits made in a scratch clone and pulled, merged, cherry-picked or stashed into the worktree; clones
  under /tmp; folders named through variables; mixed-case paths; hard links. Every one of them ends in a push-up,
  and nothing at push-up checks ownership (cmd_push_up and gate-push.sh at 73d769a).
- Ruling: `codeteam push-up` checks every path the push changes, from the lane branch's merge base with exchange to
  the commit being pushed, counting both sides of a rename and every deletion. Each path must be one the lane may
  edit by the zone guard's own rule (share/claude-hooks/zone-guard.py: `in_zone_rel`, a zone's own reference docs by
  `owns_doc`, lockfiles by `LOCKFILES`; a whole-repo lane with walls, anything not in another lane's area). Paths
  are compared exactly as git records them, so `V2/x` is not inside `v2`. For a lane with walls, a path that matches
  another lane's area when case is ignored is refused too. When any path fails, nothing is pushed and the refusal
  lists each path and the lane, or the orchestrator, that owns it. There is no override flag: a lane that needs such
  a change sends one NOTE to the orchestrator (global rule 3).
- Why: one check at the one gate every route passes. The guard stays as the early warning; this is the wall.
  Case: APFS is case-insensitive by default, so `V2/x` and `v2/x` are one file on disk; treating them as different
  only costs a refusal the lane fixes by spelling the path as the manifest does. Never fold case to let a path
  through.
- Done by: the cli lane (bin/codeteam cmd_push_up), reading the lanes' owns from team.json through the same
  function the guard uses (where it lives is the lanes' call; moving it into share/ is the zone lane's part). Gate: tests
  that a push-up is refused for a commit with an out-of-zone file, a mixed-case path (`V2/x` from a lane that owns
  `v2`), a rename out of the zone and a deletion out of the zone, and passes for an in-zone change and a zone's
  own reference doc; the refusals fail against today's push-up. A table test that the push-up check and
  zone-guard.py agree on the same paths, so the two rules cannot drift.
- Not taken: (a) a warning only (it changes nothing at the gate); (b) an override flag (the route the check exists
  to close); (c) a list of owned paths of its own (a second answer to "what is this lane's"); (d) more patches to
  the guard alone (R-1 showed the routes outnumber the patches).
- Amended 2026-11-02 (S-7): another zone's reference docs (docs/reference/<ZONE>_*.md and its public copy, given to
  that zone by `owns_doc`) are that zone's area, so a whole-repo lane with walls may not change them; push-up names
  that lane. As built in walls-followups.

## R-4. codeteam's push gate runs the zone lane's shell tests (2026-11-02)

- Question: Q-3 (the rest, after decision 105's zone-test-one): add zone/tests/*.sh to codeteam's gate, so the zone
  lane's shell tests run at every push-up, squash and promote? Today's gate (teams/codeteam.toml:31) is
  `pytest -q v2/tests` and `py_compile bin/codeteam`.
- Ruling: yes. The gate also runs each zone/tests/*.sh script once and fails if any fails.
- Why: three scripts, about 20 s (the whole gate took 23.5 s on integration, Orc-Codeteam 2026-11-02); the zone
  lane's guard and status-line changes are otherwise checked by no gate.
- Done by: the orchestrator, editing teams/codeteam.toml:31 (Bob's go-ahead is this ruling), after it has run the
  new gate line on integration and seen it pass, so the gate does not go red for every lane at once.
- Not taken: running them only in the zone lane's own zone-test (other lanes' changes to bin/codeteam and share/
  break them too); adding tests/run.sh (minutes, and it touches git worktrees).
