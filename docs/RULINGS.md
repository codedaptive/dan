# Rulings

Frozen 2026-11-28, history only: nothing is added or amended, and nothing here is cited for what to build. The specs under `docs/design/` answer every question, and `docs/adr/` records why and when they changed (Bob, 2026-11-28; product.md "The spec, and ADRs").

**Reading these rulings under branch flow v5 (added 2026-11-08; R-18, R-19).** Rulings R-1 to R-17 were written for
the v2 flow. Under R-18, v5 wins wherever they conflict (`docs/design/SPEC-branch-flow-v5.md`; as built,
`docs/design/SPEC-branch-flow-v5.1.md`). Read their v2 words as follows:

| v2 word | v5 reading |
|---|---|
| feature | work order |
| lane branch, `unit/<lane>/<feature>`, standing lane worktree | the work order's tree, `<team>/wo/<lane>/<name>`, cut from integration's tip |
| push-up, push to exchange, PUSHED | the coordinator queues a landing: `codeteam-land land <wo>` |
| exchange | gone: work reaches another zone only through `integration`: a landing puts it on `landing`, and a promote brings it into `integration` |
| pull-down | the coordinator's `wo-pull`: integration merged into the work order's tree |
| integrate, READY integrate | the landing: Stage 2 checks the work order, Kong reviews it before it lands (Stage 3), and Stage 4 merges it onto `landing` |
| promote, READY promote | Stage 7: the validation runner promotes by itself, and `codeteam-land promote` runs Stage 7 now; base moves only to a `landing` commit whose Stage 6 run (`validate-run`, `land/validation-results.jsonl`) passed every test, with every test failure at or before it fixed at or before it (SPEC-branch-flow-v5.4 Stage 7; R-22 as v5.4 replaced it) |
| `--untested`, a lead's test record as evidence | gone: only the landing gate's runs count |

A ruling whose only subject is a v2 mechanism with no v5 counterpart stands as history.

Bob's rulings for the codeteam repo as this fork holds them, numbered R-1, R-2, ... and never renumbered. R-1 to R-25 are shared with production's register; from R-26 the two number apart, and a ruling carried from production's has production's number in its heading. Kept by Designer-CodeteamJJ.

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

## R-7. /opt/homebrew/bin is first in every PATH codeteam sets, after codeteam's own wrapper folders (2026-11-02)

- Question: Bob, 2026-11-02, after R-5: "/opt/homebrew/bin should be first in any path we can control." R-5 fixed
  bin/codeteam:78 only; bin/codeteam-rt:24 and bin/codeteam-throttle:8 still put the system folders first, and
  the throttle's PATH has no Homebrew at all.
- Ruling: every PATH codeteam sets or prepends puts /opt/homebrew/bin ahead of every system folder (/usr/local/bin,
  /usr/bin, /bin, /usr/sbin, /sbin). The one exception: codeteam's own wrapper folders (codeteam's bin/, v2/bin/,
  a team's TOOL_DIR/bin) stay ahead of Homebrew, because the cargo, swift, xcodebuild and sccache-wt wrappers work
  only by shadowing the real tools.
- Why: one python3 and one git everywhere codeteam starts a tool (R-5's reason, for every line, not one). What
  Homebrew-first swaps, checked 2026-11-02: only git (and its four helpers), openssl, pip3 and python3 exist in
  both /opt/homebrew/bin and a system folder; codeteam calls neither openssl nor pip3; Homebrew has no awk, sed,
  grep, bash, make, lsof, sysctl or renice, so no shell script changes behaviour. The wrapper exception keeps a
  future `brew install` of a wrapped tool from silently bypassing compile slots, cargo-target and sccache.
- Done by:
  - the zone lane: bin/codeteam-rt:24 to R-5's order (`/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin:`
    + the caller's PATH); bin/codeteam-throttle:8 to the same list, with the comment saying why;
  - the cli lane: a test in tests/run.sh that fails when any PATH a file in bin/, share/, zone/ or v2/ sets or
    prepends puts a system folder ahead of /opt/homebrew/bin, failing against today's codeteam-rt and
    codeteam-throttle (saved/ and tests' own deliberate fixtures excluded).
  Already compliant, unchanged: bin/codeteam:78 and :1507/:1529, v2/codeteam2/team.py:402,
  share/claude-hooks/worktree-create.py:12 and worktree-remove.py:7, v2/smoke/run.py:27.
  Outside the repo (Bob's): a `PATH=` line of the same order at the top of his crontab.
- Not taken: Homebrew ahead of codeteam's own wrappers (the literal reading; it would let Homebrew's tools bypass
  the wrappers); fixing lines as each one breaks (the 04:08 outage was that).

## R-8. Standing go for promotes; Bob's go only for manifests, team state and severe findings (2026-11-02)

- Question: Bob, 2026-11-02 (#1064), after Q-4, Q-7, Q-10, Q-12 and Q-13: each promote waited on a question to him
  even when Kong had cleared the set and the merge gate was green.
- Ruling: the orchestrator promotes whenever Kong has cleared the set and the merge gate is green, without asking.
  It restarts every loop whose code the promote changed (kill the team's `codeteam2 run`, then `ensure-loop`; no
  session ends, and a halted team stays halted), then sends Bob one line: the tip, the features, the loops
  restarted. Mechanical steps are done, not asked: READY lines, re-clears at a new tip, loop restarts, the
  docs/RULINGS.md copies of rulings. Bob's go is still required for exactly three things:
  1. editing teams/*.toml;
  2. starting, halting or unhalting a team;
  3. a Kong finding rated severity 1 or 2.
  Q-13 was the last promote question.
- Why: the questions added a wait to every deploy and changed nothing: each one came back "yes" once Kong and the
  gate had spoken. The three exceptions are the steps that act on a live team or carry a severe finding.
- Done by: the orchestrator, from Q-13 on. The cli lane copies this entry. Unchanged: R-6 (a gate change is still
  proven by a real push-up before it promotes) and rules/product.md's restart rule (now done without asking).
- Not taken: a go per promote (what this replaces); a go only for promotes that change the v2 loop (the restart
  ends no session, and Bob ruled it mechanical).
- Amended by R-22 (Bob, 2026-11-10): main is promoted only by Stage 7 and only when no fix work order is open. No
  promotion by hand under R-8 skips that rule.
- Superseded in part by SPEC-branch-flow-v5.4 (Bob, 2026-11-10): R-22's "only when no fix work order is open" is
  replaced by v5.4 Stage 7; see R-22.
- Amended by R-23 (Bob, 2026-11-10): removing what v5.2's "Removed from v5.1" table lists needs no go, even in a
  manifest, except fulcrum's.

## R-9. Definition of done: finish the bugs, table the improvements (2026-11-02)

- Question: Bob, 2026-11-02: after 20 hours of fixes, each turning up the next finding, when is codeteam done?
- Ruling: codeteam is done when all four hold:
  1. ~~#760 is gone in use: moot runs a full day with its lanes taking turns and no NOTE flood.~~ Withdrawn
     (Bob, 2026-11-02): not Bob's condition; the team wrote it in. Codeteam is done without it.
  2. The merge gate is green on main (pytest v2/tests, py_compile, zone/tests, tests/run.sh).
  3. ~~Every halted team comes up on main with no fix by hand.~~ Withdrawn (Bob, 2026-11-02): same.
  4. No open Kong finding of severity 1 or 2.
  Amended 2026-11-02: done is 2 and 4. Both hold. Codeteam is done. Nothing about "a day" or "no hand fixes" is a
  condition anywhere; do not restate it.
  Until then the team works only on bugs: something broken, or a severity 1 or 2 finding. Everything else (a
  severity 3 finding, a "would be better", a new check or doc line) goes in team/backlog.md and waits there,
  to be batched into one feature bundle that Bob opens.
- Why: with no finish line, every finding became a question, a ruling and a fix; most of R-3 to R-8 were
  follow-ons.
- Done by: everyone. The orchestrator routes each new item to a lane or to the backlog, by this test; Kong rates
  as before; Designer-Codeteam keeps team/backlog.md.
- Not taken: fixing everything Kong finds (the loop this ends).

## R-10. One mission, then full stop (Bob, 2026-11-02)

- Question: what does codeteam do when it comes up?
- Ruling: one mission, then STOP.
  1. The mission, one lane, in this order: push cli's runtime-harness-safe fix (branch
     worktree-agent-a87e43f492aa7199e, 18f4dc5: finish comment integrity and change review, push); bin/codeteam
     prepends Homebrew before /usr/local/bin (R-7); move tests/zone-guard.sh and tests/zone-mk.sh from the cli lane to
     zone (teams/codeteam.toml edit: Bob's go is given here); CodeGraph MCP on for every team (decision 82); aimodel
     onto catalog v4 roles.
  2. Promote, publish, commit (R-8 standing go), one DONE line to Bob. Then every lane stops. No further work.
  3. Anything found on the way goes on team/backlog.md and waits at least one day. Nothing from it is started
     until Bob opens it. The backlog's earlier entries are closed as will-not-do.
- Why: 20 hours of fixes each turning up the next finding. The system is done (R-9 amended); it runs now, and
  breaks are collected for a day before anything is touched.
- Done by: Orc-Codeteam routes the mission; Designer-Codeteam keeps the backlog; Kong rates as before.
- Not taken: working the backlog down; measuring before running.

## R-11. The deck opens R-10's pause for one feature (Bob, 2026-11-02)

- **Question:** R-10 stopped every lane, and new work was to wait until Bob opened it. Request #1158 asks lanes v2 and zone to build the deck. Is that work open?
- **Answer:** Yes. Bob opened it in chat on 2026-11-02 ("you can resume work"). The one feature `deck` is built to `specs/SPEC-deck-2026-11-02.md`:
  - lane v2 builds `v2/codeteam2/deck/`, with its tests in `v2/tests/test_deck.py`, and adds one hook-in line in `cli.py`;
  - lane zone adds the pid records for the compile slots and the warm lock.
  - Acceptance runs on a scratch team only. Choices go in `v2/DECISIONS.md` and results in `v2/RESULTS.md`. The promote is under R-8.
- **Reason:** the problems the deck shows were each found after the fact, by reading logs (spec §Why). The deck only reads, so it cannot change a team (spec §What it is, Acceptance 5).
- **Not chosen:**
  - Waiting out the day: Bob opened it himself.
  - Reopening the Waiting list along with it: those items stay Waiting until Bob opens them.
  - Any action in the deck: it is out of scope (spec §Not in this version).

## R-12. The build queue replaces Waiting item 9 and opens zone and v2 for it (Bob, 2026-11-03)

- **Question:** item 9, the wait for a compile slot counting against the Bash time limit, was held for design. What is the fix, and who builds it?
- **Answer:** the build queue, to `specs/SPEC-build-queue-2026-11-03.md`:
  - typed queues (full, post, pre, dev) share one CPU budget;
  - jobs run outside the agent's shell; agents submit and wait in bounded steps (`zone-tool job submit/wait/status`);
  - `codeteam-slot` asks the same runner.
  - Lane zone builds it, zone.mk targets included (zone owns zone.mk; S-16), and records its choices in zone/docs/build-queue.md.
  - Lane v2 replaces the deck's slot rows with the queue view (spec §What the deck shows), in the same feature and promote, so the Builds panel never goes blank.
  - The catalog's class lines (one per role) and the zone-tests WAITING step are Designer-Codeteam's, written once zone/docs/INTERFACE.md shows the final verbs. Orc installs them after the promote, with Bob's go.
  - The feature name is `build-queue`.
  - Acceptance runs on a scratch team only, and the promote is under R-8. It feeds the deck's Builds panel.
- **Reason:** the time limit is Claude Code's, not the slot's. Only moving the wait out of the timed call fixes it (waiting-review item 9).
- **Not chosen:**
  - Raising the Bash limit: it hides the problem (c443a7d stays as a backstop).
  - Taking a slot before the timed call: it still holds one line for every kind of run.
  - Leaving item 9 in Waiting: Bob opened it.

## R-13. Bookkeeping edits to teams/*.toml need no question to Bob (Bob, 2026-11-03)

- **Question:** product.md and R-8 keep every teams/*.toml edit for Bob's go. Do edits that only describe work already promoted (Q-17) need it?
- **Answer:** No. Orc-Codeteam makes them under R-8's standing go, in or right after the promote they follow:
  - naming a new file in a lane's `owns`;
  - a lane's job line;
  - comments.
  - Anything that changes how a team runs (lanes, models, caps, sessions, start, halt, unhalt) still needs Bob.
- **Reason:** Bob, asked Q-17's three bookkeeping lines: "I don't care." They change nothing a team does.
- **Not chosen:**
  - Asking Bob each time: it fills his queue with edits he does not need to see.
  - Dropping the manifest rule entirely: lanes, models and caps change a live team.

## R-14. The spec is law (Bob, 2026-11-03)

- **Question:** when a finding, a measurement or a fit to the crew suggests something other than the spec, does the team change course?
- **Answer:** No. The spec is always right. Lanes, the guard, the orchestrator and the designer build exactly what it says:
  - a finding that conflicts with it does not change the build;
  - a gap it leaves open is filled in its own direction, never against it;
  - only Bob changes a spec.
- **Reason:** Bob, 2026-11-03, after three overrides in one day: Q-16 tuned the spec's numbers; Q-18 deleted the job environment the spec keeps; Designer-Codeteam's class lines moved `pre` and `post` off the roles the spec names. All three are withdrawn.
- **Not chosen:** treating a sev-1 finding as grounds to change the spec's behaviour. Severity is Bob's call (Q-18: "not a risk").

## R-15. The deck gets a new look, to SPEC-deck-look (Bob, 2026-11-04)

- **Question:** Bob, 2026-11-04 00:5x: "I saw the next deck. It's not as graphic as the sample I provided. It can be a lot better organized and made good looking." Is that work, and to what?
- **Answer:** Yes. Feature `deck-look`, lane v2, built to `specs/SPEC-deck-look-2026-11-04.md` and its mockup (`specs/deck-flight-120.png`; in colour `deck-flight-120.ans`). Bob's sample is Claude Flightdeck (https://github.com/scasella/claude-flightdeck), and the look follows its design language:
  - only the drawing changes (`v2/codeteam2/deck/render.py` and its tests); the snapshot, keys, budgets and read-only rule stay;
  - every item SPEC-deck §Screen lists stays on screen, for each session or for the cursor's session in the focus box;
  - three departures from SPEC-deck's text, which the sample asks for, are named in the addendum (256 colours, short session rows, a log that follows the cursor's team); Bob may veto any of them.
  - The promote is under R-8.
- **Reason:** Bob asked for it. The deck spec said what data to show but carried no picture, so the lane drew tables. The first addendum (00:57) guessed at the look and Bob rejected it ("you didn't come close"); this one follows his sample.
- **Not chosen:**
  - Holding it a day under R-10: that wait is for things the team finds, not for Bob's own requests (R-11, R-12).
  - New data or keys: outside SPEC-deck.
  - The first addendum's own look (boxed tables, 16 colours): Bob rejected it.
- **Amended 2026-11-04 (second pass, Bob 15:3x-15:4x):** Bob's fixes after his first look (masonry tiling, rounded budget, DISK for every team, unreadable session values, `1 team`, `✉` mail apart from `◎` broadcasts) are the same feature. Items 3, 4 and 6 also change `collect.py`, and `--json` gains keys with none changed. Bob closed the deck with this pass ("finish up what we have and call it done").

## R-16. The build queue has no load guard (Bob, 2026-11-04)

- **Question:** Q-19, 2026-11-04 01:2x. The build queue's load guard held every `dev` and `pre` start while the 1-minute load was over 36 (2 x cores). Load ran 48-68 with the CPU 54-60% idle, so 26 builds waited and the budget sat at 0/6. Raise the line, or what?
- **Answer:** Remove the load guard. Bob: "stop blocking builds on load; the system will never be at a low load. I never asked for the load limiter."
  - Load never holds a start.
  - The swap guard (over 90% stops `dev`) stays.
  - SPEC-build-queue :43-46, :94 and acceptance 5 are amended to say so, and SPEC-deck-look drops the load bar.
- **Reason:** on this Mac the load average counts sleeping and waiting threads from about 40 sessions, so it never drops below the line. The guard stopped builds without protecting anything.
- **Not chosen:**
  - Raising the line to 72 (Designer's Q-19 and Orc's #1224 recommendation): it keeps a limiter Bob never asked for.
  - A guard on idle CPU instead: same reason.

## R-17. The deck gets motion and finer gauges, to SPEC-deck-motion (Bob, 2026-11-04)

- **Question:** Bob, 17:3x, after seeing ideas lifted from claude-tui and claude-code-statusline: "We can do animation. They help." and "The deck will move to forge as a terminal screen so I'm approving a round of improvements." What is the round?
- **Answer:** Feature `deck-motion`, lane v2, built to `specs/SPEC-deck-motion-2026-11-04.md`: motion that shows something true (working sessions breathe, running builds sweep, new mail flashes, gauges ease, live swimlanes flow; `--no-motion` draws still) and finer gauges (context colour heats with its fill, eighth-block bars, a one-line tool trace, a per-turn sparkline with compactions, turns until compaction). SPEC-deck's budgets stand. `--json` may gain keys, none changed. Promote under R-8.
- **Reason:** Bob lifted SPEC-deck-look's "no animation" and approved a round before the deck moves to Forge.
- **Not chosen:** the pace notch bar (no daily allowance exists to measure against); decoration with no data (matrix rain, shimmer, companions); relaxing the CPU budget (Bob's).
- **Amended 2026-11-04 night (Bob):** the CPU budget is measured and recorded, never a gate: "do not let the build fail for arbitrary reasons that includes that 1.5% threshold". deck-motion pushes now; the 1.5% target of deck-collect-cost is dropped.

## R-18. After the v5 move-over: codeteam's rules and workflow stand; the pre-shutdown test-only hardlines are lifted (Bob, 2026-11-08)

- **Question:** After the v5 move-over (2026-11-08), which rules still stand? Teams are still holding work under orders made before the shutdown. For example, moot's R-345 puts product work behind the test fixes, so Mootx01-App's k787 waits (moot #11145). Do the rulings of the v2 flow still bind?
- **Answer:** Bob, 2026-11-08 05:4x: "the only rules that stand now are follow the codeteam rules other preshutdown hardlines about fixing tests only are lifted; you must work in the work flow for codeteam."
  - What stands: the codeteam rules every team installs (`team/claude/rules/`: global, crew, product, team layout) and the codeteam workflow, branch flow v5 (`~/devlop/codeteam/docs/design/SPEC-branch-flow-v5.md`): work orders in wo trees, landings through `codeteam-land`, Kong's review of each landing.
  - What is lifted: every pre-shutdown hardline that limits a team to test fixes only, such as moot's R-345 ordering of product work behind the test re-lands. Product work and test work go ahead together, as work orders.
  - Where an older ruling (here or a team's own) conflicts with v5, v5 wins. An older ruling's words for the v2 flow (exchange, push-up, pull-down, integrate, READY) are read as their v5 counterparts or as gone.
- **Reason:** Bob's word, given after the move-over. The hardlines were stopgaps for the v2 flow's broken tests. v5's gate tests every landing, so they now hold work back for nothing.
- **Not chosen:**
  - Reviewing and amending every older ruling one by one before work resumes: Bob's line already settles it.
  - Keeping the test-only orders until each team's tests are green: Bob lifted them.

## R-19. The creator's fixes for the problems write-up (creator, relayed by Bob, 2026-11-08)

- **Question:** Of the 22 problems in `design/Designer-Codeteam/ledger/reports/codeteam-problems-2026-11-08.md`, which get fixed, how, in what order, and by whom? Bob had held every codeteam redesign until codeteam's creator answered (05:4x).
- **Answer:** The creator's answer, relayed by Bob at 05:5x. These are small fixes inside codeteam, made by the creator, in this order:
  1. **One source for lane folders (problem 2).** Each rebuild of a team's role files rewrites `team.json`'s lane folders from the manifest. The guard and the session launch keep reading `team.json`. `codeteam init` is never needed for this.
  2. **One route between teams (problems 11, 14).**
     - A message a team addresses to `codeteam` in its own store is forwarded by its loop to codeteam's store, and answers go back the same way.
     - One line in every role text says so, along with the questions format (one `- ` line per question).
  3. **Landing repairs (problems 6, 7).**
     - `land-cancel <wo>` takes an entry out of the queue.
     - `wo-retire <wo>` closes a single work order.
     - Bisect reruns the suspect's parent before blaming it, and never blames a docs-only landing.
  4. **Toolchain check (problem 8).** Both sides hash the same stream. Forge's "checkout failed" was a rewritten `Package.resolved`, not DerivedData; the creator fixed it on 11-08.
  5. **Watchdog (problem 15).** A launchd job outside the loop tells Bob when a team's loop heartbeat is more than 10 minutes old.
  6. **Hook test harness (problem 3).** It clears every `CODETEAM_*` variable by default.
  7. **Codegraph's manifest (problem 10, Q-26).** Codegraph never moved to v5. Its suite still has one real failure, so `[land] enabled = false` is right. The creator corrects DECISIONS 238's wording.
- **Left as is:**
  - CodeGraph in wo trees (problem 4) needs its own design. The creator brings it to Bob separately; #1621 stays parked.
  - Disk (problem 17) is mostly a matter of retiring trees promptly, which `wo-retire` and the idle cleaner cover.
  - The rulings and role texts that still use v2 words (problem 18) belong to each team's orchestrator, as a docs work order.
- **Settles:**
  - Q-24: fix 4.
  - Q-25: fix 3, `wo-retire`. Moot's SynapseKit tree and codeteam's zone-tool-any-python wait for it.
  - Q-26: codegraph stays on its current flow, and the manifest is unchanged.
  - Q-23.1 and Q-23.2 are not covered and stay with Bob.
- **Reason:** These are the creator's answer to the write-up, which Bob asked for before any redesign.
- **Not chosen (by the creator):**
  - A fix for CodeGraph in wo trees now (it needs its own design).
  - A disk-specific mechanism.
  - Codeteam rewriting other teams' rulings.
  - Codeteam's lanes do not build these fixes, so that their work does not overlap the creator's.

## R-20. Q-23.1, Q-23.2 and Q-27 answered: the builder lands like everyone else (the creator, with Bob's go, 2026-11-08)

- **Question:** Three questions from team/questions.md.
  - Q-23.1: Codegraph's Makefile refuses filtered runs, so the 11-06 test guard's FAIL hold could never clear for it. May a passing run clear it?
  - Q-23.2: May codegraph's `upstream` mirror branch pass branch-audit?
  - Q-27: Promote only fast-forwards, yet the builder committed straight to codeteam's main. Which way should changes reach main?
- **Answer:** The creator answered, with Bob's go (codeteam #1653, 06:2x):
  - **Q-23.1, yes.** A passing run of the same DIR, whole or filtered, clears its FAIL hold. The creator builds it as an `orc` work order.
    - Clarified (S-38, Designer-Codeteam, 2026-11-08). The hold clears when a later passing run covered the tests
      that failed. That is a whole or filtered run of the same DIR; a whole run of a wider DIR containing it; or a
      run of a narrower DIR that is a test file, or a folder holding one, that failed in that run. The last is the
      filtered run for a Makefile that refuses filters. A narrower DIR that names no failing test clears nothing.
  - **Q-23.2, yes.** Orc-Codeteam adds `"upstream"` to `branch_allow` in `teams/codegraph.toml`.
  - **Q-27, option 1.** From now on the creator makes no direct commits on main. Its changes are `orc` work orders: they land through the gate and Kong's review, and reach main by `promote` (DECISIONS 245).
    - The switch: main merged integration (438ea44, merge f57caea), and integration moves once to main's tip under the land lock.
    - After that, `promote` fast-forwards again and nobody merges by hand.
- **Also reported (the creator, same message):**
  - Codegraph is on v5 (D244), which settles Q-26 the other way from R-19: codegraph moved after all. It was adopted with ten upstream timing test files named as known-failing (they fail at load 80-90). It is not green, so its promote waits for a green run.
  - Fulcrum is the only team not on v5 (Bob: later).
  - A new problem: the guard hook aborts git's automatic `pack-refs` on main ("refs/heads/main cannot be deleted"), so loose refs never pack.
- **Reason:** These are Bob's answers, given through the creator. Option 1 is v5's own rule (nothing reaches integration except by a landing) and Bob's R-18.
- **Not chosen:** Q-27 option 2, a promote that merges.

## R-21. The rulings register does not merge by union (Designer-Codeteam; confirmed by Bob, 2026-11-08)

- **Confirmed by Bob (Q-29, 2026-11-08):** R-21 is Bob's ruling. The register holds Bob's rulings only; the
  designer's own calls go in team/settled.md as S-entries.

- **Question:** Kong's F-2 on union-logs, through Orc #1847. union-logs makes `DECISIONS.md`, `CHANGELOG.md`,
  `RULINGS.md` and `*_CHANGELOG.md` merge by union, and a union merge never conflicts. When two work orders edit the
  same or neighbouring lines, both keep their whole hunks. When two take the same entry number, both land. Neither
  case gives a warning; Kong reproduced it with the landing's own `merge --squash`. Should `docs/RULINGS.md` be on
  that list?
- **Answer:** No. `RULINGS.md` leaves the union list. `DECISIONS.md` and the changelogs stay on it.
- **Reason:**
  - The register is a governing document, read as one voice.
  - It takes amendments in the middle (R-15's second pass, R-17's night amendment, R-20's S-38 clarification). That
    is the edit a union merge duplicates.
  - It has one source: Designer-Codeteam's ruling texts, copied by cli one at a time. So it rarely conflicts, and
    when it does, someone has to read it.
  - The append-only logs that bounced landings (six bounces on `DECISIONS.md` in one morning) are what union is for.
- **Not chosen:**
  - Union for every log: Kong's probe shows silent duplicates.
  - No union at all: union fixes the `DECISIONS.md` bounces, which Bob approved.
- **For the creator, its own call (union-logs is its work):**
  - A landing check that refuses a log with a duplicate entry number. Union removes the conflict that used to catch
    colliding D-numbers (problems write-up, item 19).
  - Kong's F-3(b): the installed block is recognised by its marker only. Taking `RULINGS.md` out of `UNION_LOGS` will
    not reach a repo that already has the block unless `install-hook` rewrites the block.

## R-22. main is promoted only by Stage 7, and only when no fix work order is open (Bob, 2026-11-10)

- **Question:** Q-46, from Orc #3445.
  - At 06:15, main was promoted to 761b0b1 (branch flow v5.2 Stage 4).
  - Two severity 2 findings were open at the time: agent-acbb0e755adb4f895#1 (Nagatha) and #2 (Kong).
  - R-8 item 3 keeps such findings for Bob's go, and none was given.
  - Should Stage 4 stay on main?
- **Ruling (Bob's words):**
  1. "On Q-46, keep Stage 4 live on main and fix forward. Finding #1 goes in v52-sets and #2 in v52-fixes, as
     planned."
  2. "main was promoted at 06:15 to 761b0b1 with two severity 2 fixes still open. v5.2 Stage 7 promotes only when no
     fix work order is open, so that promotion broke the spec, whether Stage 7 made it or Orc made it by hand under
     R-8."
  3. "From now on, main is promoted only by Stage 7 and only when no fix work order is open. No promotion by hand
     under R-8 skips that rule."
  4. Orc adds a test showing Stage 7 refuses to promote while a fix work order is open. Orc also checks whether
     761b0b1 was promoted by Stage 7 or by hand, and why.
- **Why:** this is `docs/design/SPEC-branch-flow-v5.2.md` Stage 7: "When a commit passes Stage 6 with no new failure
  and no open fix work order, move the team's base branch". It is also `rules/product.md`: "main changes only when
  Stage 7 promotes a commit that passed Stage 6 with no open fix work order".
- **Changes:** R-8's standing go to promote no longer covers a promotion while a fix work order is open. R-8's other
  terms stand.
- **Done by:** Orc-Codeteam, for the test and the check. Designer-Codeteam's reading of item 3 while Stage 7 is not
  yet built is S-58 in team/settled.md.
- **Follow-up (Bob, 2026-11-10, with Q-47):** "On 761b0b1: the plan is accepted. Orc lists the open findings before
  every promote until the promote check lands in v52-stage5." Orc's plan (#3467): R-22's promote check and its test
  go in v52-stage5, and Stage 7's refusal test goes in Stages 6 and 7.
- **Superseded by SPEC-branch-flow-v5.4 (Bob, 2026-11-10), from the landing of v54-land and v54-docs:** "only by
  Stage 7" stands, and so does "No promotion by hand under R-8 skips that rule". Its "only when no fix work order is
  open" is replaced by v5.4 Stage 7: base moves only to a `landing` commit C that passed Stage 6, with every recheck or
  validation failure at or before C fixed at or before C. A fix work order for a review finding never holds promotion.

## R-23. Anything in v5.2's "Removed from v5.1" table is approved by the spec (Bob, 2026-11-10)

- **Question:** Q-47, from Orc #3467. Under R-22 nothing is promoted while a finding is open. Two severity 3 findings
  are fixed only by editing manifests, and R-8 item 1 keeps manifest edits for Bob's go:
  - v52-zone#2: `--timeout 5400` in `ZONE_TEST_FLAGS`;
  - agent-a702ade43f45970bd#1: `step_timeout_s` and `batch_max`, which nothing reads any more.
  May Orc remove them?
- **Ruling (Bob's words):**
  1. "(a), except fulcrum. v5.2's 'Removed from v5.1' table already approves removing step_timeout_s, batch_max and
     --timeout 5400, so this didn't need a question. Anything in that table is approved by the spec and goes ahead
     without asking."
  2. "Orc removes all three from moot.toml, and --timeout 5400 from forge.toml, in one work order that closes both
     severity 3 findings."
  3. "fulcrum.toml is not touched: fulcrum isn't on v5, the v5.2 work excludes it, and nothing there changes without
     Bob. If one of the findings names fulcrum.toml:48, drop that part as out of scope."
- **Changes:**
  - R-8 item 1 no longer applies to removing something the table lists, in a manifest of a team the v5.2 work
    covers.
  - Every other manifest edit still needs Bob's go.
  - fulcrum's manifest still needs Bob's go for everything.
  - The full run's `timeout_s` (`[land.alphallm]` or `[land.validate]`: moot.toml:232, aimodel.toml:156,
    forge.toml:136) counts under the table's row "Time limits on test runs". It goes in the same work order, which
    closes agent-a702ade43f45970bd#1 (S-59 in team/settled.md; Kong rulings-r23#1). Nothing reads it any more.
- **Done by:** Orc-Codeteam: one orc work order, landed with `--fixes v52-zone#2 --fixes agent-a702ade43f45970bd#1`.

## R-24. Open fix work orders no longer stop Stage 6; only Stage 7 waits for them (Bob, 2026-11-10)

- **Question:** gap 5 of Bob's stage-by-stage check, from Kong agent-aa40f88d95f1b8100#1 (S-61 in team/settled.md).
  Stage 6 step 1 runs only on a commit with no open fix work order. That makes step 4's "already failing with one
  open" and "now passing: close it" unreachable. Should Bob delete those two cases, or take Orc's option (a) from
  S-52?
- **Ruling (Bob's words):**
  1. "Orc's option (a). Stage 6 step 1 becomes 'take the newest integration commit where every landed work order up
     to it is reviewed and no recheck is open'."
  2. "Open fix work orders no longer stop validation. Only Stage 7 waits for every fix to close before it promotes."
  3. "Step 4 stays as written: 'already failing with one open' and 'now passing: close it' now apply."
  4. "S-61 is replaced by this. S-52's original sentence (Stage 6 step 4 closes a fix whose test passes) is correct
     again, so withdraw the correction line."
  5. "Orc makes the change as one small work order, with a test showing that Stage 6 runs while a fix is open and
     that Stage 7 still refuses to promote."
- **Changes:**
  - `docs/design/SPEC-branch-flow-v5.2.md` Stage 6 step 1 takes Bob's text, with an amendment line under it.
  - Stage 7 and R-22 are unchanged: nothing is promoted while a fix work order is open.
  - S-61 is replaced. S-52's "Not chosen: Orc's (a)" is now Bob's choice.
- **Done by:** Orc-Codeteam: one small orc work order for the code and its test. Designer-Codeteam: the spec line,
  this entry and the settled ledger.
- **Superseded by SPEC-branch-flow-v5.4 (Bob, 2026-11-10), from the landing of v54-land and v54-docs:** v5.4 Stage
  6 keeps this ruling's rule that open fixes do not stop validation, on `landing`: it takes the newest `landing` commit
  whose rechecks are all finished. Item 2's "Only Stage 7 waits for every fix to close before it promotes" is replaced
  by v5.4 Stage 7 (see R-22).

## R-25. v5.4: review skips by the tool's record, Perkins only with a list, the move-over backlog reviewed per zone (Bob, 2026-11-10)

- **Question:** Designer-Codeteam's S-62 (v5.4 backstop rulings A1 to A8,
  design/Designer-Codeteam/ledger/reports/v54-backstop.md). Do they create loops or busywork?
- **Ruling (Bob's words):** "Changes to S-62:"
  1. "A7: a work order the landing tool creates itself skips review, identified by the tool's own record and commit
     trailer, not by its name. A name can be copied; the record can't. Everything else is reviewed."
  2. "A5: no [land].security_paths list means Perkins reviews nothing before landing. A team that wants him sets the
     list. moot's list comes to Bob when moot moves."
  3. "A4: the review backlog at move-over is done per zone, not per work order. Kong reviews each zone's whole diff
     between base and landing once. His findings become fix work orders, which follow Stage 3 like any other."
  4. "Re-review after findings covers only the new commits, as the spec says. Kong doesn't re-review what he already
     passed."
  5. "A1, A2, A3, A6 and A8 stand."
- **Why (Bob):**
  - A7 as S-62 had it is a known loop. Every document stamp the tool makes would need Kong. D304 records Kong
    refusing those stamps, with every refusal costing moot a fix-forward.
  - A5's default is busywork: every work order on a team with Perkins would wait on two reviews.
  - A4 per work order is heavy: hundreds of reviews before moot can move.
- **Changes:**
  - S-62's A7 is reversed: tool-made work orders skip Stage 3, but only by the tool's record and trailer.
  - A5's default is reversed: no list means no Perkins review.
  - A4's refusal per landed work order is replaced by one Kong review per zone of base..landing at the move.
  - A4's second part stands, and item 4 confirms it: work orders open at the move are reviewed only on their commits
    not already on `landing`.
  - The v5.4 spec corrections for A4 and A5 change to match. They land in v5.4 work order 2.
- **Done by:** Orc-Codeteam, in v54-land and v54-docs. Designer-Codeteam: this entry, S-62 and the backstop report.
- **As built at 929dd2c (D553-D565):** item 2 (A5) no longer applies (D561, Bob's ruling via the creator, #4660 and
  #4666). Stage 3 is Kong alone, and `[land].security_paths` has no reader. Perkins reviews landed work when his
  orchestrator asks and records findings with `codeteam-land finding`; he gets no feature-round REQUEST, and a finding
  of his holds nothing (rule 12).

## R-26. v5.5: the landing tool's home, union merges under jj, and the settled answers written into the spec (Bob, 2026-11-11)

- **Question:** Designer-CodeteamJJ's V55-5, V55-2 and V55-4, from Orc-Codeteam-jj's jj trial
  (design/Orc-Codeteam-jj/ledger/reports/v55-open-questions.md; detail
  design/Designer-CodeteamJJ/ledger/reports/v55-open-questions-answer.md).
- **Ruling (Bob, via creator #14):** "(a) on all three."
  1. V55-5: v5.5's seat commands (folder, join, squash, show) and the landing live in `bin/codeteam-land`, owned by
     the cli lane with `tests/{unit,integration}/land-*.py`. Not chosen: the seat commands in `bin/codeteam`;
     codeteam-land to the zone lane.
  2. V55-2: jj ignores `merge=union`, so a jj merge tool `union` (`git merge-file -p --union`) is run by the landing
     script and the Stage 6 move on each conflicted path that `git check-attr merge` reports as `union`, and only
     those; any other conflict goes back to the zone. Not chosen: every conflict back to the zone; one file per entry.
  3. V55-4: S-1 (the guard), S-2 (the zone stays on its pending squash), S-3 (a moved squash with an empty interdiff
     keeps its approval) and the §14.2 correction (codeteam's union rules are in `.git/info/attributes`) are written
     into SPEC v5.5 §7.1, §7.4, §14.1 and §14.2 as drafted.
- **Why:** one tool holds every jj move (S-1); the union tool gives git's result exactly (jj trial, trial-4 a); the
  spec should say what the team settled.
- **Done by:** Orc-Codeteam-jj, the manifest (5443ddc) and the union tool; Designer-CodeteamJJ, this entry and the
  spec text (work order v55-spec-text).

## R-27. jj settings live only in the team folder, through JJ_CONFIG, for every jj call (Bob, 2026-11-11)

- **Question:** the jj trial set `snapshot.auto-update-stale` with `jj config set --repo`, which jj writes under
  `~/.config/jj`, outside the team folder (creator #28). Then V55-6 (Orc-Codeteam-jj #30): v5.5 agents run jj
  themselves, outside the landing and seat commands.
- **Ruling (Bob, via creator #28):** "jj settings live only inside ~/devlop/team-codeteam-jj.
  snapshot.auto-update-stale (and any other jj setting) goes in a config file in the team folder that JJ_CONFIG points
  to; never use 'jj config set --repo' or '--user', because jj writes those to ~/.config/jj. v5.5's landing and seat
  commands set JJ_CONFIG before running jj."
- **Ruling (Bob, via creator #34):**
  1. V55-6 (a): "JJ_CONFIG goes into the manifest's [env] when v5.5 is switched on, so every session's own jj calls
     get the team settings." Not chosen: agents call jj only through a seat wrapper.
  2. SPEC v5.5 §11 gains "These settings live in a config file in the team folder that JJ_CONFIG points to, never in
     jj's user or repo config."
  3. SPEC v5.5 §9.2 becomes "its newer work is moved onto the new origin, as step 3 does" (S-2 leaves the publishing
     zone with work above its squash).
- **Changes:** the trial's leftovers in `~/.config/jj` are deleted (creator); the jj-trial-1/2/4 sandboxes need the
  setting again through JJ_CONFIG if reused.
- **Done by:** creator, the clean-up; the cli lane, JJ_CONFIG in codeteam-land's jj calls; Orc-Codeteam-jj, the
  manifest `[env]` line at the v5.5 switch-on; Designer-CodeteamJJ, this entry and the two spec lines (work order r27-jj-config-2).

## R-28. v5.5: wall globs, request folders at the zone move, G8 wording, one jj wrapper, orc as a zone (Bob, 2026-11-11)

- **Questions:** Designer-CodeteamJJ's V55-7 to V55-11 (detail: design/Designer-CodeteamJJ/ledger/reports/v55-open-questions-answer.md).
- **Rulings (Bob, via creator #177 and #361):**
  1. V55-7: the landing tool's wall check matches owns globs (production 57417cd); cli's owns keeps `tests/unit/land-*.py`.
  2. V55-8 (a): a zone with open request folders is not moved at Stage 6 step 3; it moves once they have joined. §9.3 says so. Not chosen: moving them anyway (breaks §9.4, loses unsaved edits).
  3. V55-9 (a): §8 step 4 moves origin to integration, refused if origin is not where the script last saw it (S-5). Not chosen: `jj git push`.
  4. V55-10 (b): one jj wrapper first on the sessions' PATH, built by the zone lane, sets JJ_CONFIG and a jj-only XDG config folder in the team folder (S-6). It replaces V55-6's `[env]` JJ_CONFIG line, which is dropped. §11 says so. Not chosen: XDG_CONFIG_HOME in `[env]` (moves gh's and git's config); agents running no jj.
  5. V55-11 (a): `orc` is a zone: its folder the whole repository, Kong reviews its squash, the landing script lands it; nothing else moves integration (S-1). §2 says so. Not chosen: v5.4's git path beside v5.5; orc work through the owning zone.
- **Done by:** zone lane, the wrapper; cli lane, orc squashes in the landing; Orc-Codeteam-jj, no `[env]` JJ_CONFIG at switch-on; Designer-CodeteamJJ, this entry and the spec text (work order v55-spec-text-2).

## R-29. Three kinds of test: full drives of the landing flow are validation, not integration (Bob, 2026-11-12)

- **Question:** the slow-tests report (design/Designer-CodeteamJJ/ledger/reports/slow-tests-2026-11-12.md, creator #697 and #706): the `tests/integration` landing step takes 22-31 min, over the 15-minute rule.
- **Ruling (Bob, via creator #814):** "the test design is wrong, not just slow."
  1. A unit test tests one function.
  2. An integration test tests the interface between two kits, kit by kit. At landing only the changed kit is tested: its interface tests, and its direct callers' tests of it. A kit's own zone integration tests run with it.
  3. A validation test is the full drive: all the integration tests again as a safety net, then a harness that tests every operational feature against a validation measure.
  4. test_land_v55_lifecycle_real.py, test_land_v52_e2e.py, land-flow.py, land-docs.py and review-after-landing.py are full drives of the landing flow. They are validation, not integration, and leave the landing check. land-flow.py tests v5, which nothing runs: delete it. The v5.4 full drive runs only where v5.4 is used.
  5. What stays in integration calls the code in-process (not 30-40 program starts per file), on a small fixture repo built once per file and copied per test. The target is under 5 minutes for the whole step. Nagatha writes the fixtures and the in-process tests.
  6. "This weakens no check: every flow is still tested, at the right level and time."
- **Fits the spec:** SPEC v5.5 §2 (ZUT, integration test), §8 steps 2-3 (G7, the changed functions only) and §10 step 3 (G9, every test). No spec text changes.
- **Done by:** Nagatha, the moves, the deletion and the in-process tests (work orders in design/Designer-CodeteamJJ/ledger/reports/test-groups-814.md); team codeteam, rule 11's text; Designer-CodeteamJJ, this entry.

## R-30. The bake-off worker may set its effort too: medium, high or xhigh (Bob, 2026-11-12)

- **Question:** V55-14, which replaced V55-12. `bakeoff-worker` keeps the model a run names (S-8, landed 13e08a6). The Agent tool takes only sonnet, opus, haiku or fable there, and the guard drops `effort`, so a run's effort is its agent file's. May a run set effort too?
- **Ruling (Bob, 2026-11-12, to Designer-CodeteamJJ):** "a bake-off can try efforts: medium, high and xhigh."
- **Changes:** for `bakeoff-worker` only, agent-effort-guard keeps `effort` when it is `medium`, `high` or `xhigh`. Each start's log row records the effort as well as the model. Every other agent still loses both. How the guard treats any other effort: S-8.
- **Not chosen:** model only (the designer's pick); any effort the Agent tool takes.
- **Done by:** zone lane, the guard change, its unit tests and a hand-check that the Agent tool takes the three efforts; Designer-CodeteamJJ, this entry and S-8 (work order r30-bakeoff-effort).

## R-31. The landing tool's integration tests are Nagatha's; its validation drives are the orchestrator's (Bob, 2026-11-12)

- **Question:** V55-13. R-29 has Nagatha delete land-flow.py, move land-docs.py and rewrite the `land-*.py` integration tests in-process, but the manifest walled `tests/integration/land-*.py` to cli (V55-5 (a), R-26 item 1; teams/codeteam-jj.toml:50). Who does that part?
- **Ruling (Bob, via creator #888):** "yes."
  1. In teams/codeteam-jj.toml, `tests/integration/land-*.py` moves from the cli lane's owns into Nagatha's walls: integration tests are Nagatha's.
  2. `tests/unit/land-*.py` stays with cli: unit tests are the coders'.
  3. The full-drive files being reclassified as validation (test_land_v55_lifecycle_real.py, test_land_v52_e2e.py, land-docs.py, review-after-landing.py) are the orchestrator's: validation is the repo orchestrator's.
  4. "Land it as an orc work order, then re-render roles."
- **Changes:** R-26 item 1's "with `tests/{unit,integration}/land-*.py`" now covers the unit tests only.
- **Done by:** Orc-Codeteam-jj, the manifest change (an orc work order) and the role re-render; Designer-CodeteamJJ, this entry (work order r31-test-walls, carrying R-30's queued commit b5f5865 so the two do not collide).
- Amended by R-40 (Bob, 2026-11-14, V55-23 via creator #2799): item 1 is sorted file by file. A tests/integration/land-*.py
  file that tests only the landing tool is the zone lane's and moves to zone/tests/integration; one that crosses into cli
  or v2 stays in tests/integration and stays Nagatha's. Done by Nagatha's v55-23-sort (ed361f1b): 25 files moved;
  land-fixes-b.py and land-retire-unregistered.py stay. Orc's manifest comments follow (manifest-v55-23-comments).

## R-32. Comment-only landings: detected from the files, no build and no tests, Kong still reviews (Bob, 2026-11-13)

- **Question:** none from this team; Bob's instruction, via creator #1343 ("Bob, 2026-11-13, go").
- **Ruling (Bob, via creator #1343):**
  1. "Detect, never trust a flag: at land, for every changed file strip comments from the base and the new version (per language) and compare what is left; identical in every file means comment-only. It extends today's docs-only check (.md only: no build, no tests)."
  2. "Comment-only skips compile, integration tests and the recheck: Kong's review before landing still happens, then it lands. Validation still runs on the next promoted commit, so nothing escapes the full drive."
  3. "These count as code, not comment, so a change to them means a normal landing: Rust /// and //! doc comments that contain code blocks (doc tests); Python docstrings; Swift /// doc comments with compiled snippets."
  4. "The landing record says 'comment-only: no build, no tests', as docs-only does."
  5. "Tests for each rule, including a comment change inside a Rust doc-test block landing normally."
  6. v5.5: "put the same check in v5.5's landing path (a comment-only squash goes from Kong's approval straight to landing, skipping G7's integration tests). Designer: add it to SPEC v5.5."
- **Changes:** SPEC v5.5 §8 step 5 (new) and §12's G7 row. How the spec reads it: S-18.
- **Done by:** team codeteam (Orc-Codeteam), the v5.4 check in production; Orc-Codeteam-jj, taking it in the next production merge and ordering the v5.5 check in the landing path, with its tests; Designer-CodeteamJJ, this entry and the spec text (work order r32-comment-only).

## R-33. Test time per landing: the zone suite split, WO-2 delivered, lanes cut by job, no v5.5 landings yet (Bob, 2026-11-13)

- **Question:** the designer's finding: every code landing runs the same suites three times, about one to two hours from landing to main (creator #1415).
- **Ruling (Bob, via creator #1415, "go"):**
  1. "Zone lane splits its suite by R-29: its unit tests stay at landing; its real-jj and shell drives move to validation. A work order under existing rules."
  2. "Nagatha delivers WO-2: tests/integration under 5 minutes, with the proof."
  3. "Re-cut codeteam-jj's lanes by job so a change reaches only the zones it touches." Lanes by job, each owning named folders and files, none of them the whole repo. The designer drafts the cut; Orc lands it as an orc work order on Bob's go in this message.
  4. "Questions for Bob are three lines."
  5. "Do not switch your own landings to v5.5 yet."
- **Changes:** teams/codeteam-jj.toml's lanes. Draft: design/Designer-CodeteamJJ/ledger/reports/lane-cut-1415.md. Its §1 found that v5.4's reach takes a lane's scope from Package.swift or Cargo.toml; with neither in this repo, every lane is reached by every change, so item 3 pays only once reach uses owned paths and deps (team codeteam's, through Orc). tests/run.sh leaving the gate is V55-15.
- **Done by:** zone lane, item 1; Nagatha, item 2; Designer-CodeteamJJ, the draft and this entry (work order r33-test-time); Orc-Codeteam-jj, the manifest work order and the reach request to team codeteam.

## R-34. tests/run.sh is the runtime lane's suite, not a gate; R-29's three kinds of test hold for every team (Bob, 2026-11-13)

- **Questions:** V55-15, raised with creator #1415's lane cut (design/Designer-CodeteamJJ/ledger/reports/lane-cut-1415.md §5): v1's shell tests (tests/run.sh, about 6 min) run as a serial `[land] gates` step before every landing's tests, Bob's own placement (creator #357). V55-16, from Orc-Codeteam-jj #1432 (Orc-Codeteam #1431, D423): R-29 was in this team's register only, and rule 11 for every team still called a several-unit real-git drive integration.
- **Rulings (Bob, 2026-11-13, to Designer-CodeteamJJ):**
  1. V55-15 (a): tests/run.sh becomes the runtime lane's own tests, out of `[land] gates`. It runs beside the other lanes' suites, and once reach uses owned paths (creator #1430), only when runtime or what it depends on changes. Not chosen: keeping it a gate on every landing.
  2. V55-16 (a): R-29's definitions apply to every team. Rule 11 takes them: a unit test tests one function; an integration test tests the interface between two kits; a validation test is the full drive. Production moves land-comment-only.py, land-docs.py, land-flow.py and review-after-landing.py to validation in one patch and runs tests/validation before each deploy. Not chosen: R-29 for codeteam-jj only.
- **Changes:** R-29's "Done by: team codeteam, rule 11's text" now rests on Bob's ruling. Creator #357's placement of tests/run.sh is replaced.
- **Done by:** Orc-Codeteam-jj, item 1 in the lane-cut manifest work order; team codeteam (creator, Orc-Codeteam), rule 11's text and production's moves; Designer-CodeteamJJ, this entry (work order r34-run-sh-and-rule-11, carrying R-33's queued commit a7b4c17 so the two do not collide).

## R-35. The 15 minutes count the tests' run time, and a suite over them is flagged, not held; a unit test that drives several functions is in the wrong group (Bob, 2026-11-14; production's R-26)

- **Questions:** both are team codeteam's, raised on this team's landings.
  - Q-stage2-wait (Orc-Codeteam, on the figures in design/Designer-CodeteamJJ/ledger/reports/wo2-proof-stage2-time.md): Stage 2 was over 15 minutes in all of this team's last 12 landings (15.3 to 44.1 min), 0.7 to 29.1 min of it waiting for the build queue. Does the limit count the wait?
  - Q-unit-recheck (Orc-Codeteam's report jj-4245-unit-after-landing.md, D444): tests/unit/land-v55-record-race.py (cli 90a4cdc) and production's `save_record` (in 09cd0a3) each passed their own Stage 2 and failed together at 463594b, which reached main, because no stage after landing runs unit tests. Should one?
- **Rulings (Bob, 2026-11-14, via creator #2182):**
  1. "Q-stage2-wait: the 15-minute limit is the tests' run time, not the queue wait. A suite over 15 minutes gets a mechanical flag and a follow-up order to find the cause and write it up for review; it does not hold the landing. Orc-Codeteam builds it in production and tells you; carry it into v5.5 when it does."
  2. "Q-unit-recheck: no stage change. A unit test covers one function, so another change cannot break it. tests/unit/land-v55-record-race.py drives save_wo, retire_request, cmd_wo_retire and wo_file together on real files: it is an integration test in the wrong group. Nagatha: move it to tests/integration now, then check the rest of tests/unit for tests that drive more than one function or touch files, a process or git, and move those too, with the list in your hand-back."
- **Not chosen:** for item 1, a larger build-queue budget, and the wait counting as before. For item 2, unit tests in the recheck after landing (Stage 5) or in validation (Stage 6).
- **Changes:** for the 15-minute limit, as built on 2026-11-14, a step's time was its `seconds` less its `queued` in the landing record (production D433); before, the wait counted. The build time that the landed measure also takes off is in the build-time item below. The ruling does not name the five-minute target for tests/integration (R-29 item 5, R-33 item 2), whose proof creator #1552 set as the landing records on main, whatever else is running. Item 2 applies R-29 item 1 and rule 11 ("a test in the wrong group is moved when it is seen").
- **Follow-up owner (Bob's Q-slow-owner (b), via the creator, #4612, 2026-11-17; production D548):** when the slowest
  tests' zone holds no file the landing changed, the follow-up goes to the work order's own zone, whose change made the
  landing wide.
- **As built at production 929dd2c (D553-D565):** the 15 minutes count the union of the test steps' run intervals
  (D564): steps that ran side by side count once, serial ones add, and queue waits are still left out. The flag is
  made at `land`, once per batch at queue-run, and once per Stage 5 recheck batch.
- **Recheck follow-up (creator #4708, deciding Orc-Codeteam #4684 under Bob's rules, 2026-11-17; production D566):**
  "A recheck opens a slow follow-up only if the same work order's Stage 2 was also over 15 minutes; otherwise the
  flag line says load."
- **Build time (creator for Bob, #4838, Q-r26-build (b), 2026-11-18; production D585):** "a cold build is not test
  run time. zone-tool times the build apart, and R-26 counts only the tests' run." A test step's record carries
  `build_seconds`, and the 15-minute measure (`step_run_seconds`, bin/codeteam-land) leaves it out as it leaves out the queue wait. This item and the three above
  are carried from production's R-26 at 2e9bdaf (Orc-Codeteam-jj #5840 and #5844; Kong merge-production-1119b#17).
- **Under load (Bob, 2026-11-27, via creator #20149, on the next-review time-limit items 4, 9, 32, 35(c) and 40;
  slow#18, #20, #21, #23, moot slow#32 and slow#43):**
  1. Time is counted per squash. In a batch, each squash's own test steps count against the 15 minutes, and the
     batch's total is reported only.
  2. A G4 or G7 flag opens a follow-up only when the step's CPU seconds rose against the zone's last run at that
     step. Otherwise its flag line says load, as the recheck item above does.
  3. No other landing job is held while a G7 runs; R-12's shared budget is unchanged.
  4. A zone's whole ZIT group stays in the per-landing count.
- **Slow report owner in a batch (creator #20142, on Orc #7567 and moot slow#24):** a batch's slow report goes to the
  member whose own tests took the most time, with the widest-reach member (production D583) as the fallback.
- **Fits the spec:** SPEC v5.5 names no time limit, and item 2 changes no stage; no spec text changes.
- **Done by:** team codeteam (Orc-Codeteam), the flag and the follow-up order in production; Orc-Codeteam-jj, carrying them into v5.5's landing through the lane that owns bin/codeteam-land (zone after the lane cut) once production has them; Nagatha, the move and the check of the rest of tests/unit, with the list in her hand-back; Designer-CodeteamJJ, this entry (work order r35-run-time-unit-group).

## R-36. v5.5 keeps Nagatha's review after landing, for each published squash; Kong's changelog entry is dropped (Bob, 2026-11-14)

- **Question:** V55-17 (Designer-CodeteamJJ, 2026-11-13, on creator #1547; design/Designer-CodeteamJJ/ledger/reports/v55-17-review-after-landing.md). SPEC v5.5 names no step after a publish but G9, so v5.5 as built, and live on mortar, has neither Nagatha's review after landing nor Kong's changelog entry. The designer had read that silence as removal (S-10 item 1). On 2026-11-13 her v5.4 review found two real defects on work orders Kong had passed (findings v5.5#13 and v5.5#14). Which of the two does v5.5 keep?
- **Ruling (Bob, 2026-11-14, via creator #2201):** "yes b." Option (b) as asked: "Nagatha reviews each published squash, her findings become fix work, nothing waits; no Kong changelog entry". Creator's text of it: "v5.5 keeps Nagatha's review after landing: she reviews each published squash, her findings become fix work for the owning zone, and nothing waits for her. Kong's changelog entry is dropped."
- **Not chosen:** (a) neither, as built, with Kong's approval the only review; (c) both, her review and Kong's changelog entry for each squash.
- **Changes:** SPEC v5.5 §9 gains step 6, and its "Who" line names Nagatha for that step; the go for the spec text is in the ruling ("the spec step in section 9"). The review's unit is the squash. SPEC v5.4 names no unit for her rounds; as built it is the feature (roles/assistants/nagatha-land.md, "Review after landing (N features)": "For each feature named"; the landing tool's `features_due`: "Start a review round for every feature that is complete"). It is not a gate, so §12 is unchanged. S-10 item 1's reading that v5.5 has no review after landing is replaced; its reading that v5.5 has no changelog entry by Kong is now Bob's ruling. In the same work order R-35's "Done by" names the lane that owns bin/codeteam-land in place of "the cli lane" (Orc-Codeteam-jj #2197: the lane cut moves it to zone).
- **Done by:** Designer-CodeteamJJ, this entry and the spec step (work order r36-review-after-publish, carrying R-35's queued commit 08b794a so the two do not collide); Orc-Codeteam-jj, the order: the review's section in roles/assistants/nagatha-v55.md (the lane that owns roles/), the landing script asking her after each publish (the lane that owns bin/land_v55, zone after the lane cut), and word to Orc-Mortar when it lands, since mortar runs v5.5; team codeteam, the Kong row of rules/crew.md in the agent catalog, asked by Orc-Codeteam-jj.

## R-37. Four kinds of test: a ZUT tests the file you change, a ZIT the change with the rest of its zone, a RIT the interface between two zones, and validation is the full drive; no kind runs the kind below it (Bob, 2026-11-14)

- **Question:** the group disagreements of 2026-11-14. Kong's group check had been given to him in the creator's wording (#2192, 08:39): "calls one of our functions and nothing else of ours, and touches no file, process, git, database, network or clock". Read that way, a test's own temp files made it integration (S-27), and on that line the lanes and Nagatha planned to move hundreds of tests out of tests/unit.
- **Rulings (Bob, 2026-11-14 12:5x, in his words, via creator #2368 and its follow-up #2378):**
  1. "ZUT and ZIT are confined to a zone/lane; ZUT test the files you change. ZIT are the interaction with other parts of that zone. When you build you use ZUT to prove your file changes are done; ZIT check the interaction of your changes with the zone; ZIT uncover blind spots and gaps in the blast radius."
  2. Four kinds of test, not three. A ZUT tests the file you change. A ZIT tests your change with the other parts of the same zone, inside that zone only. A RIT (repo integration test) tests the interface between two zones, kit by kit, and Nagatha writes them. "A ZIT and a RIT are not the same thing."
  3. "A RIT should not have to run ZIT, and ZIT should not have to run ZUTs": each kind runs on its own, because the level below has already proved itself before the work reaches it.
  4. Validation stays the full drive after landing.
  5. Folders stay as they are; the names say which kind a test is.
- **As the creator applies it (#2368; agent catalog 589c728 and efe1d05, rule 11 and Kong's check 4):**
  - A ZUT tests the code in the changed file: its one public symbol and that file's private helpers. Anything in another file is faked, or is simple enough to use directly.
  - Rule 11's lines still hold: no network, no real database or live service, no timing.
  - A test that calls the zone's other files for real is a ZIT, and one that crosses zones is integration between kits, a RIT.
  - Tests landed under the old wording that are now in the wrong group move as they are seen, and block nothing.
- **Changes:**
  - #2192's wording is replaced; it was the creator's, not Bob's. S-27 falls with it, and S-13 holds again (team/settled.md).
  - R-29 item 1, "a unit test tests one function", reads as item 1 here: a ZUT tests the changed file's code. R-29 item 2's integration test is the RIT, and its "kit's own zone integration tests" are the ZITs. R-29 item 3 stands: rule 11 as installed keeps "all the RITs again as a safety net" in validation.
  - R-35 item 2's test for what leaves tests/unit ("drive more than one function or touch files, a process or git") reads by item 1. A test leaves tests/unit when it runs another file's code for real, or when it breaks rule 11's lines. The one test R-35 item 2 names, tests/unit/land-v55-record-race.py, is a ZIT on either reading, because it runs `cmd_wo_retire` (bin/codeteam-land) and `retire_request` (bin/land_v55/retire_request.py) for real. Its move stands.
  - Who writes a ZIT is Bob's answer to team codeteam's Q-zone-it-writer (a), 2026-11-14 (creator #2339): the lane's test-writer, red first. Nagatha writes the RITs.
- **Fits the spec:** SPEC v5.5 §2 (Terms) already names the ZUT, the ZIT, and the integration test that crosses zones, which Nagatha writes. §4 to §10 run them as separate gates: G1 ZUTs, G4 ZITs, G7 integration tests, G9 validation. Its ZUT line says "tests one single function", and Bob's words are "test the files you change". The two agree where a file holds one public symbol (the small-files rule). The line's text is kept for Bob's return, and no spec text changes here.
- **Done by:** team codeteam, rule 11 and Kong's check 4 (catalog efe1d05, installed). Orc-Codeteam-jj and the lanes, the orders built on S-27, which zone re-judged at 12:52. Designer-CodeteamJJ, for creator #2378, the list of places where v5.4 and v5.5 run one kind inside another (design/Designer-CodeteamJJ/ledger/reports/test-kinds-2378.md), and this entry (work order r37-test-kinds).

## R-38. Mortar gets a cli lane: crates/cli leaves the orc zone for a lane with its own coordinator (Bob, 2026-11-14)

- **Question:** Orc-Mortar #4372 to Orc-Codeteam. Bob had told Orc-Mortar that "the orchestrator must not run coders", but mortar's cli crate has no lane, so it sits in the orc zone and Orc-Mortar has been running its request leads (about eight on 2026-11-14). Orc-Mortar asked for a cli lane in teams/mortar.toml and starts no more cli leads until there is one. Mortar's loop runs from this repository's teams/mortar.toml (`codeteam-jj/v2/bin/codeteam2 run .../codeteam-jj/teams/mortar.toml`), not production's copy, so the change is this team's to make.
- **Ruling (Bob, 2026-11-14 21:2x, to Designer-CodeteamJJ):** "Go", on the designer's summary: a cli lane in this repository's teams/mortar.toml, landed by Orc-Codeteam-jj as an orc work order.
  1. A lane named `cli`, path `crates/cli`, with a job line in the form of the other six, and its own zone coordinator.
  2. crates/cli/tests stays Nagatha's, as each crate's tests folder does for the other six lanes (Orc-Mortar #4372: "crates/<c>/tests RIT folders stay Nagatha's").
  3. cli work orders go to the lane like the other six; the orchestrator does not run them.
- **Not chosen:** leaving crates/cli in the orc zone with Orc-Mortar running its leads, which Bob had already ruled out. Editing production's teams/mortar.toml (last changed 2026-11-11), which mortar does not run.
- **Changes:** teams/mortar.toml gains a seventh lane. The queued cli orders (WO-cli-2g, WO-cli-5c, 5a, 5b and WO-cli-7, in design/Orc-Mortar/ledger/orders/) go to the new lane once it is running. SPEC v5.5 is unchanged: `orc` stays a zone like the others (§2), and the ruling only takes a crate out of it.
- **Done by:** Orc-Codeteam-jj, the manifest work order, starting the lane once it is on main, and word to Orc-Mortar and Orc-Codeteam (designer's REQUEST #2757); Designer-CodeteamJJ, this entry (work order r38-mortar-cli-lane).

## R-39. A landing tests only what a change reaches, and the guard reads a lane's walls fresh on every check; both for v5.5 as well as production (Bob, 2026-11-14)

- **Questions:** both are team codeteam's (team-codeteam/team/questions-closed.md:40-41), sent to this team by creator #2753 "for v5.5 as well as production".
  - Q-stage2-reach2: rule 11 says a landing runs only the changed zone's ZIT and the RITs with its direct callers, while v5.4's Stage 2 runs every reached zone's whole ZIT group. Which does Stage 2 do?
  - Q-live-walls (from this team's #4309): a running lane kept the walls it was launched with, so after a promote changed zone's owns, its guard let it write outside the new walls. Which fix?
- **Rulings (Bob, 2026-11-14 21:3x, via creator #2753; team codeteam's record, creator #4379):**
  1. Q-stage2-reach2 (b): "a changed test file reaches only its own zone; a reached zone runs only its test roots that depend on a changed file (tests/integration too); the recheck follows; each team moves to rule 11's RITs as it gets them." Bob calls the old behaviour a defect against his ruling of 11-09 ("test X and what calls X"). Team codeteam's record adds that a kit's nested rust/ crate is a root of its own (D484), and that each team moves to (a) through a manifest RIT selector.
  2. Q-live-walls (a): "the guard reads the lane's own walls from the current team.json and manifest on every check, and team.json is refreshed when a promote changes the manifest. No restarts." CODETEAM_OWNS stays as the fallback.
- **Not chosen:** for item 1, (a) rule 11's RITs at once for every team, which would leave callers in a team with no RITs covered only by the type check and validation, and (c) keeping v5.4's Stage 2 until a spec revision. For item 2, (b) restarting a lane's session after a promote that changes its owns.
- **Fits the spec:** SPEC v5.5 already runs only the squashing zone's ZITs at G4 (§6 step 2) and "the integration tests for the changed functions only" at G7 (§8 step 3). It has no reached-zone run and no recheck. No spec text changes. As built, G7's narrowing is done by hand (roles/assistants/nagatha-v55.md:12), and item 1 makes it the tool's.
- **Changes in this fork** (design/Designer-CodeteamJJ/ledger/reports/r39-reach-and-walls-v55.md):
  - Item 1: G7's list (bin/land_v55/landing_list.py) selects the integration roots whose scope holds a reached path, using production's selection code once it merges (S-12). A changed test file reaches only its own zone, in that list and in §9 step 1's notes. Nagatha's step 2 runs the listed commands.
  - Item 2: share/claude-hooks/zone-guard.py and lane_walls.py take production's change by merge, resolved against the fork's absorb check (S-21). This repo's promote refreshes the team.json of every team whose manifest it changes, mortar's included, since mortar runs teams/mortar.toml from this repository.
- **Done by:** team codeteam, both in production. Orc-Codeteam-jj, the merge and the orders: zone (bin/land_v55, bin/codeteam-land, lane_walls.py) and cli (zone-guard.py, nagatha-v55.md). Designer-CodeteamJJ, this entry (work order r39-reach-live-walls, carrying R-38's queued entry so the two do not collide).

## R-40. Bob's answers to V55-18 to V55-25: four spec lines, the register's numbering, the landing tool's integration tests sorted by file, R-36 in the drawings, and the test-kind changes built (Bob, 2026-11-14)

- **Questions:** V55-18 to V55-25 (Designer-CodeteamJJ, 2026-11-14; asked in chat at 13:03 and entered at 19:2x). V55-25 was restated as V55-26 after R-39; Bob's answer to V55-25 answers both. The text proposed for 18 to 20 and 22 is in design/Designer-CodeteamJJ/ledger/reports/spec-text-for-bob.md. The detail for 25 is design/Designer-CodeteamJJ/ledger/reports/test-kinds-2378.md.
- **Rulings (Bob, 2026-11-14 21:4x, via creator #2799):**
  1. V55-18 yes: SPEC v5.5 §4 step 4 (G2) reads `jj absorb --into '<zone>..@'`: fixes go into the request's own commits (S-21).
  2. V55-19 yes: §7 step 1, "a zone squashes or reworks only when none of its request folders is open" (S-26).
  3. V55-20 yes: §7 step 6, squash-withdraw, as in spec-text-for-bob.md item 3, and never a published squash (S-25).
  4. V55-21 yes: §2's ZUT line reads "tests the files you change" (R-37 item 1).
  5. V55-22 yes: line 20 of this register says the two registers number apart from R-26 (S-30).
  6. V55-23, not the designer's pick ("stay Nagatha's"): "sort tests/integration/land-*.py one file at a time by Bob's 11-14 rule (the lane's test-writer writes its zone's own integration tests; Nagatha writes the ones that cross zones). A file that tests only the landing tool moves to the zone lane; a file that crosses into cli or v2 stays Nagatha's. The manifest walls and R-31 item 1 change to match."
  7. V55-24 yes: both v5.5 drawings show R-36's review.
  8. V55-25 yes, "build all four, runner first":
     1. the runner selects one kind by name, and an unnamed test is a ZUT that runs only in the unit run;
     2. Stage 2 runs no ZUTs: it takes the lead's ZUT record, and the `tests/unit` step goes ("two landings cannot break a unit test together");
     3. Stage 2 and the recheck run integration tests between zones, not reached lanes' whole suites. Until a lane's integration tests between zones can be picked by name, a reached lane runs only its tests that depend on a changed file (R-39 item 1); once they can, Stage 2 and the recheck run those tests only;
     4. validation runs only the lanes' validation tests.
- **Not chosen:** for item 6, keeping every tests/integration/land-*.py with Nagatha (the designer's pick, S-32 item 2). For item 8, the runner change alone, or building nothing yet.
- **Changes:**
  - SPEC v5.5 §2 (the ZUT line), §4 step 4, §7 step 1 and a new §7 step 6; this register's line 20; repo-worktree-gates-v5.5.html and repo-worktree-gates-v5.5-jj.html, each with one line after the publish line. All are in this work order.
  - R-31 item 1 ("integration tests are Nagatha's") now holds only for the tests/integration/land-*.py files that cross into cli or v2. A file that tests only the landing tool is the zone lane's. S-32 item 2 is replaced, and its items 1, 3 and 4 stand.
  - R-36's "Changes", which left the drawings unedited, and R-37's "the line's text is kept for Bob's return" are both closed by this entry.
  - The settled entries S-21, S-25, S-26 and S-30 are now spec and register text.
- **Done by:** Designer-CodeteamJJ, this entry, the spec lines, line 20 and the drawings (work order r40-bob-answers-v55, carrying R-38 and R-39 so the three do not collide). Orc-Codeteam-jj:
  - item 6: the sort, one file at a time, and the manifest walls (teams/codeteam-jj.toml, an orc work order on this go);
  - item 8, in this fork: the runner (bin/zone-tool) and the landing tool (bin/codeteam-land; bin/land_v55's zit and validation) are zone's;
  - item 8, in production's v5.4, which this team's own landings run: team codeteam's. Orc agrees with Orc-Codeteam which copy is written and which arrives by merge (S-12).

## R-41. The orc zone holds no code package: every code package sits in a lane, checked at check-team and init and by the orc zone's guard (Bob, 2026-11-14)

- **Question:** mortar's Q-orc-fix. Mortar had no cli lane for its first days, so crates/cli was written in the orc zone (which owns every path no lane owns); nothing warned, and the unlanded code could not move to the cli lane once R-38 made one.
- **Ruling (Bob's 11-14 rule, "the orchestrator must not run coders", carried into v5.5 via creator #3190):**
  1. check-team and init refuse a manifest in which a code package (a folder holding a Cargo.toml, Package.swift or pyproject.toml) sits under no lane's path, naming the folder: "crates/cli has no lane; its code would fall to the orc zone".
  2. The orc zone's walls hold only root files, docs, manifests and scripts. Its guard refuses an edit inside a code package folder and names the lane that should own it.
- **Not chosen:** leaving unowned code to the orc zone with a warning only (the case that produced Q-orc-fix).
- **Changes:** SPEC v5.5 §2, the ZWT row: one sentence on the orc zone's walls.
- **Done by:** Designer-CodeteamJJ, this entry and the spec sentence (work order r41-orc-zone-walls). Orc-Codeteam-jj orders the two checks: item 1 to cli (bin/codeteam check-team and init), item 2 to cli and zone (zone-guard.py, lane_walls.py).

## R-42. Five answers from creator #3435: two spec lines, RITs by selector here, and lanes own folders or globs, not single files (Bob's rules, 2026-11-15)

- **Questions:** V55-27, V55-28, M-codeteam-jj-rit-selector, M-codeteam-jj-share-glob, M-codeteam-jj-hook-files (designer, 2026-11-15).
- **Rulings (the creator under Bob's rules, creator #3435):**
  1. V55-27 (a): SPEC v5.5 §8 gains step 6, "On a v5.5 team the git landing queue holds only the landing tool's own cuts (docs stamps, reverts, migration); a zone's work lands only as a squash, by this stage." It records S-38 as it already works.
  2. V55-28 (a): §14 item 5 reads "jj 0.47.1 is installed; team mortar runs this flow live."
  3. M-codeteam-jj-rit-selector (a): teams/codeteam-jj.toml gets `[land] rit_selector` once cli's v55-run-sh-rit-selector lands, with the value that order defines (Bob's Q-stage2-reach2, R-39 item 1).
  4. M-codeteam-jj-share-glob (a) and M-codeteam-jj-hook-files (a): zone owns `share/codeteam_jj_*.py`; cli owns the three new hook files.
  5. The lasting fix: "owns name folders or globs, not single files". cli's and zone's owns are redone that way in one manifest change; share/claude-hooks goes to cli whole, and lane_walls.py and anything else zone owns there move under a name or folder zone owns as a glob, so the two lanes never overlap. After that a new file in a lane's folder or glob needs no question.
- **Not chosen:** a question per small-file split.
- **Changes:** SPEC v5.5 §8 step 6 and §14 item 5. Item 4 is taken into item 5's manifest change. The owns as designed: design/Designer-CodeteamJJ/ledger/reports/owns-by-glob-3435.md.
- **Done by:** Designer-CodeteamJJ, this entry, the two spec lines (work order r42-creator-3435) and the owns design. Orc-Codeteam-jj, the manifest change and the rit_selector line; zone, moving lane_walls.py (and its callers' imports) out of share/claude-hooks.
