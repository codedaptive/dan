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
- Amended 2026-11-02 (Q-6, S-8): a manifest's top-level `orchestrator_owns` list (empty by default; codeteam's is
  `["teams", "mcp.json", "windows.toml"]`) is the orchestrator's area. Every lane, whole-repo or not, is refused
  those paths, a case-only match included, by the guard and at push-up, and the refusal names the orchestrator.
- Amended 2026-11-02 (Q-8): docs/internal/reference holds a zone's own docs as docs/reference does; `owns_doc` gives
  its `<ZONE>_*` files to that zone, and the S-7 line applies to them. docs/specs is not a zone's: its specs are the
  designer's, and a lane asks Designer-<Team> for a change there.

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

## R-5. bin/codeteam puts Homebrew first on the PATH it gives every tool (2026-11-02)

- Question: bin/codeteam:77 prepends `/usr/sbin:/usr/bin:/bin:/sbin:/opt/homebrew/bin` for cron, so every
  `#!/usr/bin/env python3` tool it starts gets Apple's Python 3.9. zone-tool's 3.10 call broke the push gate from
  04:08 to 04:49 on 2026-11-02 once R-4 made the gate run it (S-9). Fix each tool, or the line?
- Ruling: the line. It stays a prepend (cron needs a PATH that does not depend on the caller), in the order the
  launch scripts already use: `/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin`. zone-tool's own
  re-run under Python 3.11+ is the orchestrator's call: drop it as redundant or keep it as a backstop. The gate
  writes the python3 and git versions it ran with into each push-up record, so a Homebrew upgrade shows as a
  change there, not as a failure (Bob #1002). No interpreter pin.
- Why: one line fixes every tool codeteam starts, and the tools follow rules/product.md's one port (Python 3.11+,
  Homebrew's python3). What it swaps, checked by Bob: python3 from 3.9 to Homebrew's 3.15; git from Apple's 2.54.0
  to Homebrew's 2.53.0 (both fine); lsof unchanged (only /usr/sbin has it).
- Done by: the cli lane (bin/codeteam:77 and its comment; the versions in the push-up record). Gate: a test that a
  tool started by bin/codeteam under a bare cron-like PATH gets /opt/homebrew/bin's python3, failing against
  today's line; a test that a push-up record names both versions; one full tests/run.sh pass for the git swap.
  Proven per R-6.
- Not taken: re-run guards tool by tool (each new tool can miss one); appending the system folders after the
  caller's PATH instead of prepending (Designer-Codeteam's first suggestion: the caller's PATH would then decide
  which python3 and git codeteam's tools get, and cron's is bare); pinning a versioned interpreter path (a hand
  edit at every Python upgrade).

## R-6. A gate change is proven by a real push-up through it (2026-11-02)

- Question: R-4 asked the orchestrator to run the new gate line on integration and see it pass before it went
  live. It passed by hand, under the orchestrator's own PATH, and then refused every codeteam push-up for 41
  minutes under bin/codeteam's PATH (S-9). What counts as seeing a gate change pass?
- Ruling: a change to a team's gate, or to anything the gate runs through (bin/codeteam's environment for its
  subprocesses included), is proven only by a real `codeteam push-up` through the new gate on a throwaway team,
  never by running the line by hand. The proof is quoted (the push-up's record) where the change is asked for.
- Why: by hand runs the line under the wrong environment; the push-up is the only run that is the real one.
- Done by: the orchestrator, from now on, for every gate edit; the cli lane writes the steps into
  docs/ (a throwaway team: init, one lane, one in-zone commit, push-up through the new gate, remove the team).
- Not taken: running the line by hand under a copied PATH (it copies today's environment, not tomorrow's); trying
  it on a live team (rules/product.md: never test against a live team).
