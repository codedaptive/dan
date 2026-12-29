# Branch flow v5.5: zones, squash landings and jj

Status: draft, written with Bob 2026-11-10. Not built. Built in isolation while v5.4 runs; replaces v5.4 when it is switched on.
Companion drawings: `repo-worktree-gates-v5.5.html` (folders and gates) and the jj version of it. Bob's request lead loop drawing describes the inside of Stage 1.

## 1. Principles

1. Every folder starts from proven code: origin.
2. Each kind of test runs at exactly one level.
3. Work moves up only when it passes. A failure goes back to whoever owns it. Origin is never rolled back.
4. One landing at a time onto integration. A landing may carry several approved squashes as one batch (§8).
5. Kong and Nagatha never work in a zone's folder. Kong reads, and his helpers fix only docs and comments and move misfiled tests, each in a folder of its own (§7 step 3); Nagatha lands through a script.
6. jj replaces our own branch and worktree handling. We keep only what jj does not do: tests, review, landing order, and the guard on integration and origin.
7. **A second run defends itself** (Bob, 2026-12-11, creator #31314, required): "Any re-test or re-check must defend that it prevents an unrecoverable error." A check, a test or a review runs a second time over work already checked only where this spec names the unrecoverable error that second run prevents, and only in the case where that error can happen. Every other second run is answered from the first run's record, by the landing tool itself, with no message, no model turn and no wait:
   - **An approval** carries to a new commit of the squash whose own patch is byte-identical to the approved one (§7 step 4).
   - **A test result** carries to a new commit whose covered inputs did not change. ccjin answers it from its `proven` receipt (principle 8). After a rebase it also carries to the rebased request wherever the zone's new commits and the request do not touch (§5 step 2; Bob, 2026-12-12, global rule 19). A G4 that selected nothing carries nothing, since missing evidence never counts as a pass (§28 step 1): every G4 works out its selection afresh and decides the selected-nothing pass again (§6 step 2). On a `jin = 0` team, where no receipt exists, a G4 pass carries only as §6 step 2 says, on a matching selection fingerprint (creator #43712, Aimodel #46825; Coord-land #43740).
   - **A Tao-check record** carries when the request's own patch is byte-identical and the move touches nothing rule 19 reruns: the zone's new commits change no path in the own diff of the request or of any unjoined member of its set, and `ccting affected` finds no file on either side that the other side's changes reach (§5 step 1; Bob, 2026-12-12, global rule 19; creator #52483 and #53107; ADR 0261).
8. **Jin decides which tests run** (Bob, 2026-12-11, creator #31538, required): "a test can only run if it can be proved to be required; Jin will not run a test that is not needed; we have to use it correctly."
   - **Through ccjin only.** Every test the pipeline runs goes through ccjin: `ccjin run` before a team's gates switch to Jin 2.0, `ccjin prove` after (below). That covers G1, G4, G7 and the landing's other test runs, G9's validation run, zone-check's test part and `make accept`. No step calls a test runner directly (`cargo test`, `pytest`, `swift test`, `go test`, `xcodebuild test`, a make test target). The one exception is a hand step under Bob's house rule 2, taken when Jin itself is the blocked tool: a live hand-step record lets that folder's tests run directly, and its output is evidence labelled `by hand` (§28 step 2).
   - **ccjin's verdict stands.** Every gate accepts ccjin's verdict as it stands. No gate keys a test result on a commit or a whole tree: ccjin keys it on the check's covered inputs, and runs a check again only when those changed or its last receipt is not `proven`.
     - **The one exception: a rebase at join** (Bob, 2026-12-12, global rule 19: "A rebase retests only where it touches the request"; land #33670). After a rebase, ccjin reads a check as not `proven` when the zone's new commits changed its covered inputs, even where the request touched none of them. At the join, such a check stands on the `proven` receipt the request earned on its own base, unless the two changes touch in its covers (§5 step 2). Both sides were already proven, so the rerun would prove nothing new. When the join cannot tell whether the two changes touch, it runs wide: every check ccjin reads as not `proven`, with the run labelled a tool fault (§5 step 2; §28 step 2). Every other gate takes ccjin's verdict as it stands. Under Jin 2.0 this exception is not needed: Jin's own pick makes it (below).
   - **Under Jin 2.0** (Bob approved SPEC-jin-2.0 on 2026-12-13, draft 25, with its detail rules: SPEC-jin-2.0 §12 and SPEC-jin-2.0-detail-rules §10, "Gates"; ADR 0156). A repository's gates switch once its Jin 2.0 recording has completed on that machine with no oversized unit left (SPEC-jin-2.0 §14; Dan first, at J7 of the 2026-12-13 Jin and Ting plan). The switch is per team (creator #34732; Orc-Dan #34741):
     - **The key.** The switch is `[land] jin = 2` in the team's manifest, which land reads with `dan.manifest.landing.jin2`. An absent key means Jin 1. Creator sets it when the team's recording completes, as team setup. The key alone decides: a `jin.toml` listed in `[land] root_files`, or one on disk, changes nothing (ADR 0170). `jin = 0` turns Jin off for the team (Bob, 2026-12-21, creator #39264: "`[land] jin = 0` decides alone"): every test runs through make (`make zone-test-one DIR=<folder> CLASS=<class>`, `make zone-test`), land's join, G4 and G7 take the make path, the zone guard does not refuse a direct test run, and a green G7 records `g7-passed` and publishes. No step calls ccjin or reads or writes a receipt, and the seats' role text names only the make targets (`zone-test-one`, `zone-test-status`, `zit`), never a ccjin command (runtime #44528, Orc-Dan #44529).
       - **The off switch refuses a team Jin call** (creator #47000 and #47016; ADR 0211 and its amendment 1).
         Seats on `jin = 0` teams still ran `ccjin prove` directly: Tao on alpha ran 546 tests, and Moot on omega
         ran 23 with one more answered by receipt. So on such a team, Jin's proof and test-selection commands
         (`prove`, `run` and `tests-for`) are refused mechanically in one of the team's trees, in two places. The
         team's trees are its checkouts, zone folders and request folders.
         - **One source of truth.** The team's manifest, named by `CODETEAM_MANIFEST` (`CCDAN_MANIFEST` after the
           names cutover, §30), read through the one `land.jin` resolver in `dan.manifest.landing`. There is no
           second setting that could disagree with it. Runtime carries the manifest variable into every session
           and every queued job where it is missing.
           - **The two answers** (shared's Kong check #47452, Orc-Dan #47469; ADR 0211 amendment 3). Both are pure
             and never raise, and every caller asks them instead of keeping a copy.
             - `jin_explicitly_off(team)` is true only when the manifest's `[land]` is a table whose `jin` is the
               integer 0.
             - `jin_off_team_tree(team, folder, team_root)` is true only when `jin_explicitly_off(team)` holds and
               the folder is the team root or lies under it, read lexically. It is false for a missing, empty or
               non-string root or folder. The caller passes absolute paths it has resolved itself.
             - The zone guard and slot admission both call `jin_off_team_tree`.
           - **The team root** (buildq #47604, from Kong on buildq 8f86b8ce4; ADR 0211 amendment 4). It is
             `landing_root`'s: the manifest's `worktree_root`, or `~/devlop/team-<manifest stem>` when that is
             absent or empty. Land, the watchdog and slot admission already use it, and the zone guard moves to it
             from `session_root`, as hooks' fix-forward. So there is one answer to "is this a team tree".
           - **A root that cannot be expanded.** A `jin = 0` manifest whose team root cannot be expanded, such as
             an unset variable in it, gives no team tree, so `jin_off_team_tree` is false and admission admits the
             call. It also writes one tool-fault line, `jin-off-root-unknown`, naming the manifest and the root
             (§28 step 5), so creator fixes the setup. The record names tool `ccdan`, which the tool-owner map routes,
             never `ccdan slot`, which it does not (ADR 0211 amendment 5). The zone guard still judges the call in a seat. This
             matches amendment 2's admission of an unreadable manifest: when admission cannot tell, it admits
             rather than refusing calls it may not own, and the fault line keeps the gap visible.
         - **The zone guard (hooks).** It refuses those commands when a seat or subagent runs them. That includes
           the wrapped routes the guard already unwraps: the checkout's `bin/ccjin` wrapper, `codeteam-slot ccjin …`,
           an absolute path to the real `ccjin`, `env`, `bash -c` or `sh -c`, `xargs`, `parallel` and the launcher
           forms. It judges Jin under both program names, `ccjin` and `cjin`, the name some docs use, though no
           `cjin` program is installed today. The refusal names `make zone-test-one DIR=<folder>`.
         - **Slot admission (buildq).** `codeteam-slot` refuses them before it writes a job, an inherited or held
           ticket included. It exits 2 with its one `ccdan slot: ` line, so a script that reaches `ccjin` through
           the PATH shim is refused too. No ticket is created, no job is queued, and nothing falls back. It refuses
           only when it can read the manifest and that manifest sets `land.jin = 0` explicitly. With no readable
           manifest it admits the call as today, because an unknown team must not refuse every `jin = 2` team's
           proof. Runtime's propagation (above) is what keeps that case rare.
         - **What still runs.**
           - Jin's diagnostic commands: the info forms (`--version`, `-V`, `--help`, `-h`, `help`), plus `show`,
             `status`, `checks` and `proven`, which read and select nothing to run.
           - **An info flag on a refused command** (Coord-buildq #48184; ADR 0211 amendment 5). `prove`, `run` or
             `tests-for` with `--help`, `-h`, `--version` or `-V` prints and runs nothing, so it is admitted. The set
             is one, kept once in code, and both the zone guard and slot admission read it.
             - **Where the flag must stand** (FIX-FORWARD tptsnkur#121; hooks' `Chose:` line; ADR 0237). It counts
               only after the verb and before any `--`, since what follows `--` belongs to the command being run.
               For `run`, it counts only as the first word after the verb, because a later word may already belong
               to the command being run.
             - Both readers follow this one rule. A flag anywhere else leaves the call refused.
             - Two gaps in the code on develop-1.x are fix-forwards, not spec:
               - the guard keeps its own two-flag set (`jin_off_refusal.py:12`, `--help` and `-h`), not
                 `CCJIN_INFO`;
               - slot admission counts a flag before the verb, and for `run` anywhere before `--` (`jin_off.py:45`,
                 `client._flags`).
           - Isolated tests of Jin itself: Jin's own product tests, and a `ccjin` call in a repository outside the
             team's trees, such as a fixture under `$TMPDIR`.
           - A `jin = 2` team, which is unchanged.
    - **Both paths until the last team.** Land keeps the Jin 1 gate path for every team without the key, and runs the calls below for a team with it. The Jin 1 path is deleted when the last ccjin team switches.

     From the switch on:
     - **The calls.** For a request, at G1 and again after every move onto a moved zone, land calls `ccjin prove --base <zone tip>` in the request's folder. When land builds the publication tip in its integration worktree (G7), it calls `ccjin prove` there. Before it publishes, it calls `ccjin proven <exact publication tip>`, and it publishes only when that exits 0 at that moment, or when every check that failed in that tip's G7 also fails on the base: then it publishes on the `g7-no-new-failure` record, as §8 "What a publish runs" says for every team (Bob's base-reds ruling: G7 judges only the failures a change brings, G8 is not gated on base failures, and only the promote to `main` refuses on any failure; land #37798, Orc-Dan #37800). Bisection answers only from `ccjin proven` over the candidate commits and starts no runs. Every other test run this spec names (zone-check's test part, G4, `make accept`) is a `ccjin prove` in its own folder.
     - **The exits.** 0 passes, also when nothing needed to run. A rebase where the two sides do not touch proves at once, which is global rule 19 under Jin 2.0. 1 fails. 3 is Jin's refusal, a tool fault (§28 step 1): it does not pass, it is logged, and it goes to the lead with Jin's fix. 4 goes to creator and does not pass. 5 means work remains: the gate repeats the same command once, and a second 5 fails the gate with Jin's "Work remains in <worktree> …" line, so the owner runs `ccjin prove` there until it no longer exits 5.
     - **What goes.** No gate asks for a level, a group or a check list. No gate retries, reruns a flaky test, tolerates a Jin error, or bypasses Jin with a remote suite. Land keeps only Jin's result ids, never copies of proof, outcomes or output. There are no receipt files in the tree and no receipts commits (§18 item 3). Covers, levels, `--fresh`, `ccjin run`, `ccjin status` and `ccjin checks` are gone (SPEC-jin-2.0 §13).
     - **The Jin 1 lines in this spec.** Every line here that speaks of those holds only for a team whose gates have not switched. That covers receipts that stand or have failed, covers, `--fresh` reruns, flaky reruns, levels, conflicts on receipt files, receipts commits, and G9's run of every integration and validation check. On a switched team this bullet governs. Those lines are removed once every team's gates have switched.
   - **A slow unit group is misfiled.** A unit group that takes integration time holds tests that belong in the integration group (rule 11; Bob, 2026-12-03: a slow "unit" test is a bad test). They move there.

## 2. Terms

| Term | Meaning |
|---|---|
| origin | Proven code. The team's base branch (moot `develop/1.1.x`; a tool repo's `develop`, once its Backporter is set up, else `main`). Only Nagatha's landing script moves it. In a tool repo, `develop` is "a hive of scum and villainy": only we base work on it, and its history may be squashed or deleted; the Backporter alone moves `candidate` (where the next `main` is prepared) and `main` (clean and public facing) (Bob, 2026-11-19, creator #6024 and #6034) |
| integration | Where one squash at a time is landed and tested. Only the landing script moves it |
| ZWT | A zone's folder. One per zone, owned by the zone coordinator (ZC). `orc` (the orchestrator's, designer's and Nagatha's own work) is a zone like the others: its folder is the whole repository, Kong reviews its squash, the landing script lands it. Its walls hold only root files, docs, manifests and scripts, never a code package (a folder with a Cargo.toml, Package.swift or pyproject.toml): every code package is in a lane, and the orchestrator runs no coders (Bob, 2026-11-14; R-41) |
| RWT | A request folder. One per request lead, cut from its zone's ZWT |
| ZUT | Zone unit test: tests the files you change. It reaches the level below only through that level's interface, with a simple stand-in. One contract test suite per interface runs against every implementation and every stand-in, so a stand-in never drifts from the real thing (Bob, 2026-12-17, creator #35570: the house design rule's tests 5 and 6 govern; ADR 0164) |
| ZIT | Zone integration test: tests the zone's own functions together, inside that zone only. A zone may have none |
| Integration test | A test that crosses zones: a changed function and the code that calls it. Written by Nagatha |
| Full build and test | Every test, including slow and validation tests, on alphaLLM. None on a team whose manifest names `validate` (§10) |
| Quick validation | The team's small validation suite, an hour at most, run by the command its manifest names (`validate`) before `candidate` moves to `main` (§10) |
| squash | One commit holding a zone's finished work, on top of origin, with a permanent jj change ID |

## 3. Folders and indexes

One jj repository per team on this Mac, colocated with the existing git repository. Every folder below is a jj workspace on it, so commits are shared without pushing or pulling.

| Folder | Checkout | CodeGraph index | Lives |
|---|---|---|---|
| integration | Full | Full, used for Nagatha's blast radius | Permanently, one per team |
| ZWT | The zone, its in-repo dependencies, and the root build files (sparse) | The zone's checkout only | Permanently, one per zone |
| RWT | Sparse, as narrow as the request needs; the zone's owned tests count as needed, so every request folder holds them (creator #20142, on Kong via land #19756). On a ccjin team, so do the tracked covers of each check one of its paths falls under (from `ccjin checks --json`), added at the cut and at each widen, so that check can run in the folder (creator #29202; §11 step 4 gives the zone folder the same paths for G4's run) | Its own, seeded (lazily today), never the ZWT's, so a lead's own edits answer right; removed with the folder (Bob, 2026-11-19, creator #4873) | Until its work joins the zone |

The zone coordinator's session starts in its ZWT, where Stage 3 has it work, so its CodeGraph answers for the zone's checkout (Bob, 2026-11-29, creator #21344 C). Where a session starts decides two things:
- It resumes its earlier conversation only when that conversation's transcript is stored under the real path of its launch folder, since Claude Code finds a transcript by the folder the session runs in. A session whose launch folder has moved starts fresh, from its handoff.
- The check that its role files are rendered (a `.claude` folder) before it starts is made in its launch folder.

**A `.claude` folder the repository tracks** (runtime's claude-hooks-in-tracked-dir, 6aec0e069; Orc-Dan #54233; ADR 0266). The team's links (hooks, agents, skills, rules, commands, settings, agent memory) go in by name. Each free name is listed in the shared `info/exclude` and checked ignored. A name the repository already holds is left in place, and no tracked file is ever replaced or edited.
- **One writer of `info/exclude`** (house rule 1; shared's info-exclude-one-home, 4a6ec2053; ADR 0266 amendment 2). Every line Dan adds to a repository's `info/exclude` goes through `dan.paths.write_excluded(files, git, root, lines, mark=None)`. Its pure core, `dan.paths.excluded_text`, decides the new text. It appends only the lines still missing, under the optional mark comment, and writes the common directory's file even from a linked worktree. It returns whether it wrote. A git or file error is raised, never swallowed. Runtime's `link_excluded` and zonetool's ledger exclude call it, and no other code writes that file.
- **The team's settings when `settings.json` is tracked.** They go in as `.claude/settings.local.json`, by the same exclude-and-link step. Claude Code reads both files and runs the hooks of both, so the seat gets the team's hooks and keeps the repository's own settings.
- **When `settings.local.json` is taken too,** the seat starts without the team's settings. Its setup writes one §28 fault line naming the seat and both files. No other route is built until that happens.
- **A `.claude` folder that is neither tracked nor the team's** (`provision.py`; lrypynrz#7; ADR 0266 amendment 3). The team's own `.claude` holds a `.gitignore` that reads `*`. In a launch folder other than the repository root, a `.claude` without that file and with nothing git lists under it gets no team links. Setup warns `<folder>: neither tracked by git nor codeteam's; team links not made`, and the seat starts without them. Its files are not the team's, so nothing in it is moved or replaced.

Every ZWT and RWT is made in this order: the manifest's `[root_links]`, then `[land] prepare` (when its key file changed), then its Ting index seed (§14 item 3). Prepare comes after the links because it can need them: FulcrumKit's `Package.swift` reads `../../moot-pin`. v5.1's order, prepare before the links (v5.1 §2), is for v5.4's git trees (Orc #10487, Coord-land #10484).

alphaLLM keeps its own plain git clone and does not use jj.

Measured 2026-11-10 (moot): the full checkout is 0.88 GB, of which about 650 MB is docs and about 185 MB is code. Each work order tree today also carries an 843 MB CodeGraph index; 51 trees hold about 43 GB of indexes.

## 4. Stage 1: Request

**Who:** the request lead and its crew (Bob's request lead loop). **Where:** the RWT.

1. The RWT is made at the zone's newest commit: `jj workspace add <folder> -r <zone> --sparse-patterns empty`, then `jj sparse set --add` for the paths the request needs. Folders are made one at a time. A cut never takes the landing lock, and never waits for its zone's ZIT lock (Bob, 2026-12-01, creator #22757 (c)). It works out the folder's paths under no lock. When it also widens its zone's folder, it only tries the ZIT lock and holds it just for that widen; while a ZIT run, a join or a squash holds the lock, that widen is skipped, and the zone's next ZIT run widens the folder when it starts (Orc-Codeteam-jj #22918, on Coord-land #22917). So a cut waits for no landing and no ZIT run, no landing waits for a cut, a ZIT run waits at most for one widen, and a running ZIT never has its folder changed under it. On a team whose history is `ccwuji`, a cut waits for Wuji's folders lock only while one folder operation holds it (a landing's move widen, `ccwuji folder refresh`, is one such operation), up to the team's deadline for that wait, and past it reports a tool fault (§28 step 3); it never waits for the landing lock, a ZIT run or a landing's gates (Coord-land #27331). A ZIT run waits for that lock the same way, so another zone's folder operation never refuses it. It takes its zone's ZIT lock for each try only and releases it while it waits, so no join, squash or move of its zone waits behind the wait. The zone folder's first-use add before the run waits the same way (Coord-land #27601). A file the lead creates outside the sparse set joins it at the next folder-widen, when the zone's walls match it and git does not ignore it.
   - **A cut builds from its zone's warm build** (Bob, 2026-12-15, creator #35013: "builds start from the shared cache by APFS clone of the zone's warm build, not a cold build per folder"; ADR 0158). The cut clones its zone folder's build output into the new folder (`clonefile(2)`, so a clone takes no new space until written). It never starts a cold build of its own. Where the volume cannot clone, the folder starts without that output.
   A zone may hold several requests at once, and their leads run side by side, even on the same files: overlap never makes a request wait (Bob, 2026-11-30, creator #22139 (A) and #22162). The later one to join rebases onto the zone, and a conflict goes back to that request's lead (Stage 2 step 2).
   **The cut writes the task down** (Bob, 2026-12-10, via creator #30157, on the Dan charter's "what it does" 2). `codeteam-land <manifest> wo-cut <zone> <request> --goal "<what the request is for>" --done "<how to tell it is done>"` keeps both, as given, in the request's record (`<team>/land/wo/<request>.json`, keys `goal` and `done`), beside the paths the folder may change, which the record already holds. A cut missing either, or given an empty one, is refused before any folder is made, and the refusal names what is missing. A cut for a request whose record already holds both (a lead resumed in a new folder, §6 step 3) needs neither again. A cut the landing tool makes for its own steps (`--staff-as-orc`: the docs pass's stamp, the migration's move) needs neither: it starts no lead and carries no task to write down. A seat's cut, the designer's or a staff seat's included, gives both like any other. The lead is briefed with both from the record.
2. The lead plans, codes and tests by its loop.
   - **Who runs a test in a request** (creator #46905; runtime's runner-only-make-roles, Orc-Dan #46914 and #46976,
     hooks' make-runner-only; ADR 0214). Test-writers and coders, port and mechanical, never run a test or a check
     of their own.
     - The test-writer writes the failing case and hands it to the lead. A coder reports its edit to the lead.
     - The lead owns the turn the build queue granted. It normally sends the test-runner to run
       `make zone-test-one`, `make zone-test` or `make zone-check`, and it may run them itself. The runner returns
       the receipts to the lead, who passes them on to the writer or coder.
     - Red before green stays. The new case is shown failing before the code changes and passing after, and both
       receipts go in the hand-back.
     - **The zone guard enforces it** at the call, by the agent type the tool call carries. It refuses
       `make zone-test-one`, `zone-test` and `zone-check` (`gmake` too, direct and wrapped; a dry run is not
       refused), and `zone-tool test-one`, `test`, `check` and `job submit`. It refuses them to seven agent types:
       test-writer, port-coder-1..3 and mechanical-coder-1..3. The reason names the test-runner. The lead, the
       test-runner, every other type, an agent with no type, and the sessions are not refused.
     - It reads no grant record, since none exists. The queue ticket stays the lead's granted turn.
     - Why: on Tao and on Dan 2.x, subagents ran make outside the lead's granted turn. Those were role violations,
       not a dead-runner fallback (creator #46903 and #46972), so the role text says it and the guard holds it.
3. **G1, ZUTs.** The unit tests of each changed file, plus every test the request added or changed, and nothing more (Bob, 2026-11-29, creator #21424 item 2). No other ZIT or integration test runs here, even when CodeGraph names it for a changed file: ZITs run at G4, and integration tests run once, at G7. A changed Swift test under `Tests/Integration` or `Tests/Validation` runs as the one `.testTarget` that holds it, since Swift cannot run one test file alone; no other target of that group runs (creator #35335, answering the designer's question SWIFT-ZIT-BY-TARGET on Bob's 12-17 word that the designer's questions go to the dan creator; ADR 0159). Not green: root cause, then fix or return.
4. **G2, change review.** The change reviewer judges the code with G1's records. FAIL: the lead reworks, up to 3 tries. Fixes go into the request's own commits that last touched those lines: the lead runs `codeteam-land <manifest> absorb <request>` (Orc-Codeteam-jj #26252, from Coord-runtime #26236).
   - **The range starts at the request's own start** (creator #26232, from tessera #21176). The step absorbs the folder's unsaved changes into the request's own commits: those after the commit its record names as their start (`zone_boundary`, set at the cut, moved by each join, `cmd_join.py`), through the folder's last commit. For a set member it leaves out its partners' commits, as the join does. A hotfix's move of the folder (§22 step 5) records the start again, so the record is never stale. The step reads the range from the record, so no lead names it. The range is never `<zone>..@`. When a publish moves the zone onto the new origin (§9 step 3), an open folder still sits on the zone's old commits, so that range takes in other requests' old commits; absorb rewrote them, and in tessera's tools zone three request folders went divergent and conflicted and were cut again by hand.
   - **The step is built** (`cmd_absorb.py`; set ccwuji-switch part 1, main 7462dd0a). So the zone guard refuses a lead's own `jj absorb`, as it refuses the other verbs the landing script runs, and the role words name the step. Before it was built, a lead ran `jj absorb --into '<zone_boundary>..@'` with the commit from its record (`<team>/land/wo/<request>.json`), a set member `jj absorb --into '(<zone_boundary>|<partner side>|...)..@'`, and the guard held it to that form (hooks #26297).
   - Under ccwuji, `ccwuji absorb` takes no range: its own is the request's, by construction (Wuji ADR 0049: the commits between the record's base and the request's tip, less those a join already gave the zone).
5. **A comment-only request does not go through the crew** (Bob, 2026-11-18, creator #4750, D574: "Only changes to code go back through the entire process"; creator RULING #6257, 2026-11-19). #6257 reads: "A comment-only change goes through codeteam-land doc-fix (Bob, 11-18); make sure the v5.5 leads route it there." Creator clarified it (RULING #6460, 2026-11-19): #6257 named the wrong tool and meant "not the full request crew"; `doc-fix` stays Kong's own, for his findings. A comment-only change is committed by the zone coordinator in the request folder and goes up by the normal v5.5 road; no new tool.
   - **What takes it:** a request that only rewords comments or docs, including a fix-forward for a comment or doc finding. The test is §8 step 5's, applied to the request's change, with its code exceptions and its spec and rule `.md` files, both listed there. Anything else is code and goes through the whole of this stage.
   - **Who:** the zone coordinator owns it from start to join. One comment-integrity run makes the edit in the RWT, and the coordinator commits it there (creator #6460); it goes up by Stage 2 and the zone's squash. No lead, preflight, test-writer, coder or change reviewer is started, and the lead's Kong check (`spec-guard-check`) does not run. G1 and G2 do not run, nor G1 again at Stage 2 step 2. The coordinator joins it to the zone as Stage 2 says, in the lead's place.
   - **Not settled this way:** a comment-integrity FAIL, a join conflict, or a G4 failure the change is traced to makes it an ordinary request: the coordinator starts a lead with the record, in the same RWT (for a G4 failure, in a new one: Stage 3 step 3), and this stage runs whole.
   - **What still runs:** Kong's approval of the zone's squash (G5) reads it like any other change (§8 step 5), and G9 tests it with the rest whenever Stage 7 starts a run (Stage 7 step 1 starts none for landings that changed neither product code nor a validation test).
6. **Docs are written once per zone, at squash time** (Bob, 2026-11-24, STEP1-creator-2026-11-24 B.3). §26 replaces this step for the SPEC and README files and the examples: the docs seat writes them from what landed, and a request folder may not write a `SPEC*` or `INTERFACE*` file (Bob, 2026-12-11, creator #31380). A zone's interface promises are sections of its SPEC, and there are no hand-written INTERFACE files (§26 step 2). For any other doc file: a request does not edit doc files; its lead puts the doc wording in its hand-back. The zone coordinator applies every hand-back's wording in one pass, then makes the zone's squash. It applies the wording in a request folder of its own (`wo-cut`, commit it there, join), never in the zone folder: the squash takes only the commits under the zone's bookmark (§7 step 1), so an edit left in the zone folder's working copy does not go up. A comment-only request (step 5) is not held to this: its change is the wording itself, so it edits the comments and docs in its own folder, as step 5 says (S-109).
7. **Withdrawn by §26 step 6** (Bob, 2026-12-11, creator #31380): a lane's request writes no SPEC file, and the docs seat writes it after the code lands. This replaces the earlier rule that a lane's SPEC commit rode in its own request (creator #20142).

## 5. Stage 2: Join the zone

**Who:** the request lead (the zone coordinator, for a comment-only request: §4 step 5). **Where:** from the RWT onto the zone.

1. **G3.** If the ZWT is running ZITs, wait.
   - **The Tao check comes first** (Bob, 2026-12-10, via creator #30157, on the Dan charter's "what it does" 3: in the request's folder the change is checked with `cctao check`). The join refuses, before anything moves, a request whose last commit has no passing record of `codeteam-land <manifest> tool-check` (the team's `cctao check`, or its `[land] check_command`) run in the request folder on that commit's tree. Passing is tool-check's exit 0: clean, rule findings only, or rules that cover nothing. A security finding never refuses (rule 12). Nor does any other rule finding, whether of a rule about form, such as Tao's comment rules, or of a rule about code, such as `programs-run-only-in-procio`: it is a warning, and it is counted (Bob, 2026-12-18, house rule 3: only a failing test or a failing build stops work; §28 step 2; land's tool-check-form-warns, Orc-Dan #36354 and #36485). So tool-check records each run's result with the tree it checked, a clean run too; before this it recorded findings only. A run limited to paths, as in a `wo-cut --paths` folder, is recorded only when its paths cover every file the request's own diff adds or changes; one that does not cover them records nothing, and the join refuses (land's cut-paths-tool-check, f86db287c; Orc-Dan #32271). A covering path run is enough here even though a rule that reads across files sees only its paths: it has seen every line the join guards, and widening every `--paths` cut to the whole tree for a whole-tree check would make each such cut whole (the commit's `Chose:` line). The same holds when `cctao` could not run a rule on the request's base, as when the base does not build: `cctao` exits 5 with its documented next step for that case, and tool-check runs it once more with `--added-lines`, which still builds and checks the request's own tree and judges the lines the request adds. That run's exit stands, and the record names the mode that judged it (own-tree). So a request whose own tree builds and checks clean passes on a base that did not build, as a clean backout of the break does, and one whose own tree fails is still refused (Wuji-Creator #35533, creator #35553 item 7; land's tool-check-own-tree; ADR 0165). The refusal names the command to run. Until the tools are finished, a tool-check that fails on a named tool fault may be answered by a coordinator's by-hand row recording a passing direct `cctao check` (`tool-check --by-hand`, §28 step 2; Bob, 2026-12-22, ADR 0171), which the join accepts as a passing record. A move onto a moved zone (step 2) keeps the record only when three things hold, as G1's records stand after a rebase (global rule 19, "A rebase retests only where it touches the request"; creator #52483 and #53107; ADR 0261):
     - the rebase is clean, and the request's own diff is byte-identical to the one checked;
     - **no touched path:** the zone's new commits change no path in the own diff of the request, or of any member of its set not yet joined. The old base is every merge base of the checked commit;
     - **no affected caller:** `ccting affected` finds no file the request changed that the zone's new commits reach, and no file they changed that the request's changes reach.

     Otherwise tool-check runs again on the new tree. When the join cannot read an answer, whether from a git error or because Ting gives none, it keeps nothing and the check runs again: missing evidence never carries (§28 step 1). A `ccting affected` answer is unreadable when any of these hold (Coord-land #53134; ADR 0261 amendment 1):
     - its exit is not 0, or its JSON does not parse;
     - the index is not fresh;
     - a file of the call, from the own diff or a move path, is listed as not indexed, or the answer gives a nonzero
       not-indexed count without naming the files, so none can be ruled out (ADR 0261 amendment 3);
     - it names an unresolved reference to a module or path inside the repository, or it cuts its unresolved list
       (`+N more`), since a reference it does not show may be inside the repository (ADR 0261 amendment 3).

     `complete: false` from unresolved references to code outside the repository alone is readable, since an outside name cannot hide a reach between two repository files. The join asks per file (`-f FILE`), once per file in each direction, and writes one carry line per file: the file, each direction's call, and its result (no reach, reach, or unreadable with the reason). With no own-diff paths it makes no `ccting affected` call. Land built both the touched-path and affected-caller halves (squash tnsooxmnlqpkuqyvuosqplmqkzzypxot). It holds for every join: a comment-only request's (§4 step 5), whose coordinator runs the check before joining, and the tool's own join of a folder whose lead ended (step 5), which runs the check first and leaves a folder that fails it for the coordinator.
     - **A record under today's rules** (Coord-land #47459; ADR 0210 amendment 1). On the `cctao` path, the join
       takes a passing record only when its rule-file digest and `cctao --version` match the ones in force at the
       join. A record made under another rule file or another `cctao` version judged other rules, so it is not a pass
       of these. The join refuses it, as it refuses a missing record, and names `tool-check --wo <request>` to run
       again, or `tool-check --set <name>` for a source of a named set (§17 step 4). A `[land] check_command` team's
       record carries no digest or version and is taken as before.
     - **An empty check of a non-empty change is not a check** (creator #47629, from Xiu's not-indexed set; land's
       empty-own-delta-invalid, Coord-land #47645; ADR 0219 and its amendment 1). A request with own commits whose
       own diff is empty has had nothing of its own judged. Tool-check could not run there, exit 2, and records no
       pass (zone/docs/SPEC.md, "An empty own diff is not a pass"). So the join finds no record and refuses.
       - **Partner ancestry is a cause, not a test.** When a partner's side already holds this request's own commits,
         as at Xiu, where cli's 208fd123 held ting's original 830cf8d3, the refusal names that partner and points to
         §17 step 4, "The route for a set's sources": the source's join once, then `tool-check --set <name>`.
       - A partner side that holds this request's commits while the own diff is not empty is not refused. That is
         a mutual set, and §17 step 3 already leaves those commits out of the side.
2. If the zone has moved since the RWT was made, move the request's own commits onto the zone's newest commit, and G1 answers through ccjin on the rebased code (the first bullet below). Originals that any of the zone's squashes since the folder was cut already carries are dropped, never replayed, whether that squash is out, published or withdrawn (a withdrawn squash's content stays on the zone, §7 step 6); the tool records which originals each squash carries, at the squash and at each rework, and no publish or withdraw clears that record (a withdraw's `jj metaedit --update-change-id` keeps the squash's evolog link, so the walk below still finds its originals; the record is what the join reads besides the walk). A request commit whose exact version the zone already holds rewritten is dropped the same way: one that is a predecessor, in the evolog, of a commit in `::<zone> ~ ::<request>` (a squash copy, a land merge or an earlier join's rebase copy). A pure rebase of such a version, with no change of content or message (evolog steps with an empty inter-diff and the same description, as an earlier conflicted join leaves), counts as that version. An amend made in the folder after that, a new commit of the same change with any change of content or message, is the request's own and is rebased. Only the request's own commits are rebased (`jj rebase -s <first own commit> -o <zone>`), and the dropped originals are abandoned. With no squash past the folder this is the plain move (`jj rebase -b <request> -o <zone>`). A folder left behind by an earlier conflicted join is moved first (exit 3), then joined.
   - **Reading join exit 3.** A moved request needs its applicable checks and another join. Exit 3 can instead be a refusal with nothing moved, including a gate refusal, a stale landing-set chain or a conflicting partner; read the refusal, fix its cause and join again. Exit 2 reports a conflict.
   - **G1 after the rebase runs only where the two changes touch** (Bob, 2026-12-12, global rule 19: "A rebase retests only where it touches the request"; creator #33495; §1 principle 8). The zone's new commits are already proven, and the request is already proven on its own base. So the join takes Z, the files the zone's new commits changed, and R, the files the request changed. It runs again, with `ccjin run`, only the request's checks whose covers hold a file in both Z and R, or a file on one side that `ccting affected` says the other side's changes reach. Every other check of the request stands on its receipt. When no check is in that set, nothing runs again: the request's G1 receipts stand and it joins at once. No rule asks for G1 to be fresh on the exact commit, and no G1 result is keyed on a commit or a whole tree. This replaces two earlier rules: G1's records stood only when the request's own diff was byte-identical (creator #20142), and then (Bob, 2026-12-11, creator #31538) every check whose covered inputs the rebase changed ran again, which retested the zone's own proven changes at each rebase.
     - **A pick it cannot make runs wide** (Bob, 2026-12-18, house rule 3: "Ting not ready: run wide"; §28 step 2). The join cannot pick the set when `ccting affected` cannot answer for a file in Z or R: a call in it that ccting leaves unresolved, or an index ccting reports incomplete. Then the join runs every check of the request that ccjin reads as not `proven`. That run is a tool fault: the join labels it, logs it (§28 step 5) and names the cause, with the files that hold the unresolved calls, and the owner of the fix. For a call ccting cannot read in this repository's code, such as Dan's `host.<name>` calls, the owner is the lane that declares the repository's resolution rules in Ting's project config. For an incomplete index, the owner is Ting. This replaces Bob's hard error of 2026-12-12 (the jin-refuses brief, rule 2; creator #33806), under which nothing ran and the request was not joined. Running wide is slower: on this repository it once ran whole groups for 45 minutes at a join (Coord-land #33601). But it stops no work, and the logged fault sends its cause to the owner.
     - **Under Jin 2.0** (§1 principle 8, "Under Jin 2.0"; ADR 0156). On a team whose gates have switched, the join's G1 is `ccjin prove --base <zone tip>` in the request's folder. Jin's registrations make the pick this bullet describes, test by test: a test runs only when a file it is registered on changed, every file it compiles or loads (SPEC-jin-2.0 §2 rules 1 and 5). Jin's own slower paths are Jin's to build (§28 step 2). An exit that still refuses (exit 3) is a tool fault: the join logs it, and the request does not join, because missing evidence never counts as a pass.
     - **The count of rebases** (land #33670, loop's patrol-rebase-age). Each join that answers moved adds one to the request record's `rebases` count, an integer in `<team>/land/wo/<request>.json` (§4 step 1), which starts at 0. The patrol reads it and flags a request rebased 3 or more times. Under this rule that should be rare: it means the two sides keep touching, and the request needs a look.
   - A conflict is recorded in the commit and listed, and the join goes back to the request's lead. The lead resolves it, then runs G1 again. A resolution made on top leaves the older commits that hold the conflict marked conflicted, and the join refuses them. So when the folder's last commit is clean, the lead folds them with `codeteam-land <manifest> fold <zone> --wo <request>` (§9 step 3, "Conflicts a later commit already resolves"), then joins again. The fold leaves the folder's tree as it is, so G1's records stand.
   - Tests fail: back to the coders.
3. Move the zone forward to the request's last commit (`jj bookmark move <zone> --to <request tip>`). The zone only moves forward here; its tip goes to the remote when its ZITs pass (step 6).
   - **Nothing to join** (shared's join-no-commits-not-joined, Kong #33405, Orc-Dan #33407). A request with no commits of its own has nothing to move. The join answers `not-joined`, the zone stays where it is, and step 4 does not run: the folder and its branch are kept. The folder may hold edits the lead never saved, and removing it would lose them. The lead saves and joins again, or gives the folder up with `folder-remove --drop` (step 4).
4. The join keeps the RWT. The folder, its build output, its index copy, its scratch and every other local file of the request go at the request's close (step 6), as soon as its zone's tests pass and the remote holds the zone commit (Bob, 2026-12-25, via creator #52208: "Unit pass -> immediately commit into zone -> zone tests pass -> push zone to GitHub and read back SHA -> immediately close and remove checkout and all local work-order data"; ADR 0257 amendment 1). Only the request's record stays, as the evidence. This replaces removal in the join's own step (Bob, 2026-12-15, creator #35013; ADR 0158). The join prints `joined <wo>: <zone branch>` and exits 0, or 4 when the zone folder's sync failed. It writes no `removed_by`, and the record stays live, marked `joined`, until the close. The idle sweep leaves alone every folder whose record is open (ADR 0262). The removal is automatic: no agent runs `folder-remove` for a joined request, and nothing waits for integration (Bob, reconfirmed 2026-12-25, via creator #53641: "Both Dan versions must close and remove automatically on passing zone tests and verified zone push. No wait for integration or manual folder-remove"). So the join's keep ships only together with the close of step 6, never alone, since a keep without the close would leave joined folders on disk (ADR 0262 amendment 1). The removal is still the tool's, in the same step as the close, never a later sweep. When the removal fails, the close still stands: it prints `kept <wo>: <reason>; folder-remove <wo> removes it` and exits 6 (closed, folder kept). The folder stays until `codeteam-land <manifest> folder-remove <wo>` removes it. A request that is withdrawn has its RWT removed the same way. On a team whose history is `ccwuji`, Wuji refuses to remove a request folder whose work never joined, since its branch is not in the zone. Such a folder, given up, is removed with `codeteam-land <manifest> folder-remove <wo> --drop --reason <why>` (creator #28913, Orc-Codeteam-jj #28916, Coord-land #29274). That runs `ccwuji folder remove <path> --drop`, which keeps the branch's tip under `refs/wuji/dropped/` (Wuji ADR 0071), so nothing is lost. The reason is kept in the request's retired record. Without `--drop` the folder is refused, as before. The tool does this, and no agent is told (Bob, 2026-11-23, creator #14918 part 4 and #14925: "work is done and committed, then pushed to the zone worktree, and it's gone").
5. A lead joins finished, committed work at once, even if something else is not ready: the zone's squash is what waits. A folder whose lead has ended without joining is joined by the tool if its work is committed, and abandoned otherwise; no message wakes anyone for it (Bob, creator #14925). Committed work is joined only when the join can carry something and knows whose it is (land's ended-folders-lifecycle #44150, Orc-Dan #44151; ADR 0191):
   - **Every commit already carried.** Each commit is patch-equal on `zone/<zone>`, on a live request branch or under `refs/wuji/dropped/`, as after a landing or a recut. There is nothing to join, so the folder is cleaned and removed (§29 step 2), and the record names where each commit is. Patch equality alone does not count as carried (Bob, via creator #54966; ADR 0257 amendment 5): the folder's checkout must also be clean, and the carrying ref must hold the whole change, every path the commits add, change, rename or delete. Otherwise the folder is kept and named as in the next bullet.
     - **How it is checked and recorded** (land's hotfix-cleanup-deployed, b81b4abc4; ADR 0275). Only a clean folder on its own branch is checked. Each own commit must show as patch-equal (`git cherry <ref> HEAD`, every line `- `). Every path changed since the merge-base with that ref must have the same content on it. Own commits that include a merge never take this path, since `git cherry` skips merges, and they go to the join. A path that differs keeps the folder with `kept <wo>: <path> differs on <ref>`, naming the first such path. A carried folder is removed with its build output, its tip kept under `refs/wuji/dropped/`. Its record is retired with `removed_by` `carried` and a `drop_reason` naming the carrying ref and the dropped tip: `every own commit is carried on <ref>; tip <sha> kept under refs/wuji/dropped/`.
     - **The deployed line's narrower search.** The hotfix on the deployed line searches only the zone ref (`zone/<zone>`). A folder carried only on a live request branch or under `refs/wuji/dropped/` falls through to the join, as it did before. develop-1.x searches all three refs, as above.
   - **Not its own branch, or replaced work.** The folder is on a ref other than its own `req/<zone>/<name>`. Or its commits are not carried, and a later request of the same work order replaced them. Then it is neither joined nor removed. It is kept and named, with one NOTE to the zone's coordinator, who joins it, retires it, or drops it with `folder-remove <wo> --drop --reason <why>` (step 4), which keeps its tip. Joining it blind would put a stale or foreign change on the zone.
     - **The line and the NOTE** (b81b4abc4; ADR 0275). A clean folder on another branch, or on a detached HEAD, prints `kept <wo>: found <ref>; need refs/heads/req/<zone>/<name>`, or `kept <wo>: found detached HEAD; need ...`, on every pass. The NOTE goes once per HEAD: the record's `ended_kept` holds the HEAD and the reason, and a pass that finds the same HEAD sends nothing. A folder kept because a path differs (above) gets the same NOTE, once per HEAD.
6. **The passing zone tip goes to the remote, then its requests close** (Bob, 2026-12-25, via creator #52158, #52162, #52198, #52208 and #52217; ADR 0257 and its amendment 1). A request is done when its work is on its zone, the zone's tests pass on it, and the remote holds that zone commit: "Merge to zone is the completed work" (creator #52217). The order is fixed: the join, then a passing `zit`, then the push and its read-back, then the close and the removal. Nothing here waits on a squash, a landing, a publish, a sweep or a count of folders. No request, folder or request record is retained through integration: not for a squash, a landing, an integration run, a publish or a set (§17 step 8; creator #53107; ADR 0261). One kept open for any of them is a defect, reported to its zone's coordinator. Landing a zone is the team's first priority, and whatever stops it is reported as the blocker it is.
   - **Who pushes.** The tool pushes, never an agent. When `zit` passes on a zone tip (Stage 3), it pushes that tip to the checkpoint remote (§32 step 2, through its one `heads_remote` reader; §32's `save_push` switch gates request checkpoints only, never this push), then reads the remote branch back with `git ls-remote`. One push per passing run carries every request joined since, so no commit is pushed twice.
   - **A pass with set partners pushes too** (creator #55894; ADR 0275 amendment 1). A `zit` pass run with recorded set partners (§17 step 4) pushes the zone tip its row names, the zone's own commit, exactly as a standalone pass does. It reads it back and closes by ancestry in the same way. It never pushes the merge with the partners' sides or any combined tree, since that is no zone's commit and no request's work is "on its zone" there. The deployed line pushed standalone passes only, so a partnered pass left its requests open (Dan 2.x runtime, 12-25).
   - **The remote branch** is `zone/<line>/<zone>`, such as `zone/1.x/land` on codedaptive/dan (creator #52217). `<line>` is the line's develop name's suffix (`1.x` for `develop-1.x`; the whole name when it has none), so the lines that share one remote, 1.x and 2.x on dan.git among them, never write each other's zones.
   - **Never rewritten.** A push is a plain fast-forward: no force, no lease, no delete. After a zone move (§9, §22 step 5), the replayed tip no longer descends from the pushed one, so the push to `zone/<line>/<zone>` is refused. The replayed tip then goes to a fresh ref, `zone-replay/<line>/<zone>/<base>`, where `<base>` is the first 12 hex digits of the develop commit the zone moved onto, and that ref is read back and closes requests in the same way (creator #52198: "fresh immutable checkpoint refs for conflicting tips ... never overwrite history"). Later passing runs on that base move the same `zone-replay` ref forward. The prefix differs from `zone/` because git cannot hold `zone/1.x/land` and `zone/1.x/land/<x>` side by side. `zone/<line>/<zone>` itself does not follow a replay: it stays at its last fast-forward tip, and the replayed tips live only under `zone-replay/` refs (Bob, via creator #54966: "Preserve current fast-forward zone and separate replay refs, no force"; ADR 0257 amendment 5).
   - **Protected.** `zone/<line>/*` and `zone-replay/<line>/*` on the remote are the team's authorized zone branches. Dan deletes no remote branch: a remote branch's end is Wuji's tidy-up (§32 step 6), whose contract excludes these. The cron branch sweep and every branch audit, on every team, leave them and do not report them as stray (creator #52217).
   - **Close.** When the read-back holds the pushed commit, every request whose last joined commit that tip contains is closed. "Contains" means git ancestry: the joined commit itself is in the tip's history. A commit that is only patch-equal to one in the tip does not close its request, since patch equivalence alone does not show the whole work survived (Bob, via creator #54966: "verify full landed changes including paths and a clean checkout"; ADR 0257 amendment 5). The close retires its record as any closed request's is (`<team>/land/wo/<request>.retired.json`), and the retired record keeps the joined commit, the ZIT record (on a ccjin team, only the commit the ZITs proved), the remote branch, the pushed commit and the read-back. On a team that tests through ccjin, the test evidence is in the zone's database only (creator #52209: "ccjin evidence in zone DB only"). That is ccjin's one machine-local database for the repository, shared by all its zones and request folders, which answers `ccjin proven <commit>` (Jin 12.1; creator #53199; ADR 0257 amendment 4). Dan keeps no Jin store of its own, per zone or per request. Jin 2.0 keeps no receipt in the tree (§18, "Check receipts"). The request's record names the joined and pushed commits and copies no Jin result, verdict or receipt: anyone who needs the verdict asks ccjin for that commit. The folder holds none either. So the evidence never needs the folder. No closed request's folder is reopened or reused. Later edits are new requests cut from the zone.
   - **Removal at the close.** In the same step, the tool removes each closed request's folder and all its local data (step 4). Unique work is never discarded: a folder holding a commit or an unsaved path that the pushed tip lacks is kept and named, with one fault line, as §32 step 3's removal rule keeps one. A folder is removed only when its checkout is clean and its HEAD is in the pushed tip's history; one the close cannot check is kept the same way. A request whose zone has not yet passed and pushed keeps its folder until then. The close waits on its own zone's passing run and push, and on no squash or landing. A set member's run waits for its partners only because its change does not compile without theirs (§17 step 1, "Only a compile dependency"). That dependency is the team's first priority to clear.
   - **A failure closes nothing and holds nothing else.**
     - **A pass stays a pass** (Bob, via creator #54966: "A passing test result stays a pass; separately report any
       failed publication or cleanup with actionable nonzero operation status, preserve folders until verified"). The
       ZIT record of a passing run is never rewritten when its push, read-back, close or removal fails. That failure
       is reported on its own, by a nonzero exit of the operation that failed and a line naming the next step, and
       the folders stay until the push is verified and the removal checked.
     - A failing `zit`, a failed push and a read-back that does not match are each the team's first priority (creator #53641 and #53670: "Failed push or mismatch is priority one"). A failing `zit` is Stage 3's, owned by the zone's coordinator.
     - A push or read-back that fails writes one fault line, `zone-push-<outcome>` (§28 step 5), naming the remote, the branch, the commit and git's own reason. The owner is creator (team setup) for an unreachable remote or a refused push, and land for anything else.
     - **Each git call has a deadline** (b81b4abc4; ADR 0275). The push, the replay push and the read-back each run under 10 minutes (§28 step 3's row for the zone push). One past it has its process group killed and writes `zone-push-timeout <remote> <branch> <tip>: no answer in <n> s`. A remote that gives no answer counts as unreachable, so the owner is creator. It closes nothing, and the command exits 7.
     - The work stays on the zone. To retry, run `codeteam-land <manifest> zone-push <zone>`. It pushes the zone's tip only while that tip's ZIT pass stands (`standing_zit_pass`, §6 step 4) and runs no test (§1 principle 7). Otherwise the zone's next passing run pushes it.
   - **No remote.** A team with `local_only = true` or `heads_remote = "none"` pushes nothing, and its requests close on the passing run. A remote that is a local path or a `file://` URL is not a checkpoint remote (§32 step 2). It writes `zone-push-no-remote`, owned by creator, and closes nothing. Every reader of the value takes this one sorting (ADR 0280): the zone push writes `zone-push-no-remote` and never exit 7 for a local path (exit 7 is only the missing remote of item 4), a request checkpoint is not switched on (as `none`), and the evidence reader reports "no checkpoint remote" rather than comparing against it.
     - **How the reader sorts the value** (b81b4abc4; ADR 0275). With `local_only` unset and `heads_remote` not `none`, the value (`origin` when blank) is read in this order:
       1. A remote the repository has: its configured URL is used. A URL in scheme or scp form (a `:` before the first `/`, not `file://`) is a checkpoint remote and is pushed by name. A URL that is a path or `file://` is `zone-push-no-remote`.
       2. No such remote, and the value is a URL in scheme or scp form: it is pushed as given. The save-push reader
          reads such a value off when its repository folder is missing, or when its part before the colon holds `/`
          (a folder path) (decision save-push-colon-remote-missing-folder; ADR 0291).
       3. No such remote, and the value holds `/` and names an existing path (a relative one starts at the repository): a local path, so `zone-push-no-remote`.
       4. Anything else: a bare name the repository lacks, or a value holding `/` that is no existing path, absolute or relative. That is a missing remote: one fault line, `zone-push-unreachable heads_remote <name> <branch> <tip>: no such remote` (`origin` in place of `heads_remote <name>` when the key is blank), owned by creator. It closes nothing, and the command exits 7. `ensure_ccwuji_repo` passes the same name to Wuji as its `checkpoint_remote`. A test proves the push against an isolated bare remote it injects through the reader's interface, so this refusal never stands in a proof's way.

## 6. Stage 3: Zone integration tests

**Who:** the zone coordinator. **Where:** the ZWT.

1. Put the ZWT on the zone's newest commit (`jj new <zone>`).
2. **G4, ZITs.** Run the zone's ZITs, inside the zone only. While they run, no request joins (G3 waits). A G4 that selects nothing to run passes only when the zone holds no integration test file; a zone that holds one and selects nothing fails G4 (Bob, 2026-12-07, through creator #25410 (2): "Only a zone with no tests at all may pass with none"; narrowed by Bob, 2026-12-08, through creator #26260: only integration-group test files count). A zone that holds only unit or validation tests passes: G4 runs ZITs, and its unit tests still run at G1, so no test is skipped. The integration test file, the zone's own files and the failure line are as SPEC-tatertot-stage5 §2 (G4) gives them, on a team that runs ccjin or not. On a team without ccjin, G4 has selected nothing in two cases: it builds no zone-test step (no test root of the zone applies), or every step it ran has a test record that says `NO TESTS` (the run started and found no test, as ccjin's exit 4 does, SPEC-tatertot-stage5 §2). In either case G4 prints `no zone integration tests` and passes only when the zone holds no integration test file, and fails when it holds one. This is G4's rule; it does not change which steps a landing's reach builds after G4.
   - **For a member of a set**, G4 runs on a merge of the zone with each partner zone's newest commit, and its pass is recorded against those partner commits (§17 step 4, Orc-Dan #41140; ADR 0172). This step's text is the rule for a zone outside a set. A zone counts as a member here only while its joined work since the base carries a work order the set names, read as §17 steps 5 and 8 read a squash's. A member zone whose joined work carries none runs this step's plain G4 on its own newest commit, with no partner merge, and its squash lands alone (§17 step 5). A pass recorded on a partner merge does not stand for that squash, since it tested another tree (creator #43833, from Coord-land's answer to creator #43803; ADR 0185).
   - **A failed receipt answers no verdict here either** (creator #29792, REQUIRED, from moot #29753, #29755, #29775 and #29783 and Orc-Jin #8183; Orc-Codeteam-jj #29801; creator #26919 item B). On a team that tests through ccjin, a check whose last receipt records `failed` or `broken` (ccjin's record of a fault of the machine), or `flaky` where flaky does not count, is not answered from it: G4 runs that check again with `ccjin run --fresh <check>`, as G7 does (§8 step 3, rule 2). A `proven` receipt still answers. `codeteam-land <manifest> zit <zone> --fresh` runs fresh each check G4 selects whose last receipt is anything but `proven`, a counted `flaky` included, for a fault of the machine rather than the code (a full disk, memory run out). A `proven` receipt answers even under `--fresh`: the charter's always-true 7 runs a check again only when the files it covers have changed or its last run failed (Bob, 2026-12-10, via creator #30157, decision 3 of the Dan gap list; Orc-Codeteam-jj #30163). At moot on 12-10, a check that failed on a machine fault was answered from its failed receipt at each zit ("nothing it covers has changed; not run again"), with no way to run it again, and moot's develop Rust fix waited behind it.
   - **What a G4 pass carries on a `jin = 0` team** (creator #43712 from Aimodel #46825; Coord-land #43740). The team has no receipt, so G4's own record is the evidence. A pass carries to a new zone tip only when both hold:
     - it ran at least one test;
     - its recorded selection fingerprint matches the one worked out at the new tip. The fingerprint covers the lane's owned folders and lane record, `test_globs`, `root_files`, the integration and skip keys, the steps with their test command (manifest and `team.json`), and the integration test files at the tip.

     A pass that selected nothing, or a record with no fingerprint, carries nothing, and G4 selects and runs again. At aimodel's aa09381f5, Model-Oracle's zero-test pass carried after two integration test files and an explicit test command were added, because the reach had not changed, so the new tests never ran.
   - **`zit <zone> --fresh` on a `jin = 0` team** runs again each selected step whose last record is not a pass, for a fault of the machine. A pass whose fingerprint matches still answers, as a `proven` receipt does above (the charter's always-true 7). To distrust a carry made before fingerprints existed needs no flag: such a record has no fingerprint, so a plain `zit <zone>` runs it.
3. Fail: the fix is a new request, cut under its own name from the zone's newest commit (Stage 1 step 1), which holds the failed request's joined commits. A new lead works it, briefed from the order and the records (rule 21: a lead ends when its change joins). The failed request's RWT stays until its close (Stage 2 steps 4 and 6): the first passing run that holds its joined commit closes it, with the fix. A cut of the same work order is refused while that folder is there (`work order <wo> exists`; ADR 0262).
4. Pass: the zone may send its work to Kong (Stage 4). The squash takes the pass only while it stands at the zone's tip (`standing_zit_pass`); when the zone moved since, its ZITs run again first, for the checks the move reached (step 5). A squash of code G4 never saw would go up as tested (Orc-Dan #41140; ADR 0172).
5. If the ZWT was moved onto a new origin since its last ZIT pass (Stage 6 step 3), G4 runs again before Stage 4, for the checks whose inputs the move changed (§1 principle 7). A move that changed nothing in the zone's reach leaves G4's record standing, and nothing runs.

## 7. Stage 4: Approval

**Who:** the zone coordinator makes the squash; Kong reviews, his comment-integrity subagent fixes doc and comment findings, and his test-mover helper moves misfiled tests (step 3). **Where:** the shared repository; Kong reads with no folder, and each of his fixes is made in a folder of its own (step 3).

On a team with approval by the landing tool (`[land] approval = "scripted"`), §21 takes the place of steps 2 to 5: the tool approves the squash, and no model reviews it before it lands.

1. Make the squash on the current origin from the zone's own changes:
   - `jj new <origin> --no-edit`
   - `jj squash --from '<origin>..<zone>' --into <squash>`
   This moves the zone's changes, not its files, so work that landed meanwhile is never overwritten. The zone's emptied commits are abandoned.
   Then the zone's bookmark is set on the squash and the ZWT is put on it (`jj bookmark set <zone> -r <squash>`, `jj new <squash>`), so the zone keeps its work until it is published (Stage 6 step 2).
   A squash takes only the work that has joined, and a zone may be squashed while request folders are open (Bob, 2026-11-23, creator #14219; replaces R-40 item 2's wait for the squash). With a folder open, the squash is built from copies of the joined commits, and the originals under every open request folder stay untouched until that folder joins; its join then drops the originals that squash, or any later one of the zone's, already carries, moves only the request's own commits onto the squash (Stage 2 step 2), and keeps the folder until the request's close (Stage 2 steps 4 and 6). Making the squash rebases no open folder: jj would move it under its agent (§9 step 4), which split mortar's WO-join-1c into a divergent change (S-26). The builder's real-jj test proves it: open a folder, squash, edit in the folder, then join it, with no divergent change.
   A rework (`codeteam-land squash` while the zone's squash is out: the work joined since is folded into it, keeping its change ID) also takes only the zone's joined commits, and leaves every open request folder of the zone where it is. That holds whether or not a lead runs in the folder, and whether the folder was cut from the squash, from work above it, or before it. Nothing is moved under a working lead, and no request folder holds the rework (Bob, 2026-11-30, creator #22110 (1), from Tessera #18332, where a found-work folder held a milestone's re-squash; this replaces the rework's move of the zone's folders and its exit 3 for a running lead, creator #21358). Each such folder is rebased at its next join, as Stage 2 step 2 rebases any folder the zone has moved past: its own commits go onto the zone's newest commit, and the originals the reworked squash already carries are dropped.
   Any other folder open on the squash, one that is not a request folder of this zone, still holds the rework until it has joined or been removed.
   **A squash on integration is not changed until it publishes or is backed out** (creator #48988, from Dan 2.x
   #48982 and Moot #90353; ADR 0232). Once G6 has merged a squash onto integration, a rework of it is refused, exit 5,
   with no commit made and no bookmark moved. The refusal names the landing that holds it and says to squash again
   once that landing publishes or the squash is backed out. A withdraw is refused already (step 6), and Wuji refuses a
   fold of a squash in a landing batch (§11, "Kong's fold", step 2). `approve` likewise refuses, exit 5, an approval
   at any other commit of a squash whose landed commit is still on integration, unless that commit's patch is the
   landed one's (step 4). A send-back is not refused: it drops the approval, and G8's re-read takes the member out
   (§8 step 4). The work joined meanwhile stays on the zone. After the publish, §9 step 3 moves the zone, and that
   work goes up in its next squash. After a back-out, the squash is reworked as before. A changed squash under a
   landing that is already testing it throws away the landing's G7: at Dan 2.x, approved 08f27fe57 was replaced by
   b93d86058 while it was staged, and at Moot, CorpusKit's d673fabc86 was replaced by afba35800c during an 85-step
   run.
   A squash, a rework included, is refused while any commit it takes, the zone's tip included, is one jj marks as conflicted (the `conflicts()` revset over those commits), and while the tip's tree holds a `.jjconflict-*` path, which is how jj stores an unresolved conflict. The check comes before anything is made: a refused squash exits 2 having made no commit and moved no bookmark, since a squash made first could fold the conflicted commits into one that loses the tip's resolution (land, Orc-Codeteam-jj #25149). The refusal names each conflicted commit with its files to resolve. When the zone's tip is clean and only older commits stay conflicted, the refusal names the fold that clears them instead (§9 step 3). No gitignore hides those paths (Bob, 2026-12-01, creator #22242, from aimodel #21704: a zone move left about 4,000 such paths in training's tree, and nothing stopped a squash holding them).
   A zone whose joined change waits on another zone may keep that change back and squash the rest (§19).
2. Message Kong "ready for approval" with the squash's change ID.
3. **G5.** Kong reads the squash by its change ID, read-only, and checks whether it would merge onto integration. His first review is the whole review (Bob, 2026-11-18, creator #5182), made in one pass: he sends one full list. The finding graders run in the lead's Kong check, before the work reaches him, not in this review (Bob, 2026-11-19, catalog 92244b4).
   - Clean: his approval is recorded against the change ID and the squash's commit ID.
   - Code findings: back to the zone coordinator. Nothing lands.
   - **A published squash is not sent back.** A send-back of a squash already published (§8 step 4) is refused, exit 5: nothing is recorded and its approval stands. Origin is never rolled back (Stage 7 step 4), so a finding on published code is a fix-forward for its zone, as a published squash is never withdrawn (step 6). §8 step 4's hold of the approvals lock decides which side of the publish a send-back falls on (Kong, Orc-Codeteam-jj #24316 and #24401, from land).
   - A conflict with integration only in `Cargo.toml`, `Cargo.lock` and shared list files (§20 step 4) is not a finding and never sends the squash back. It is resolved at landing (§8 step 1).
   - **Dropping a send-back.** A sent-back round that does not stand is dropped with `codeteam-land sent-back-drop <change> --reason <why>`: `findings --open` stops listing it. G8's re-read (§8 step 4) is unchanged, so the squash still publishes only once Kong approves it again at its commit (land #19206, Orc-Codeteam-jj #19209).
   - **Review by fix-forward** (the manifest's `review = "fix-forward"`; unset, review sends back as above; Bob, 2026-11-27, creator #19449; fact 9edb131a). Kong sends no code finding back: he approves the squash and, once it is published (G8), files each code finding of his own as a fix-forward for the owning zone. **The publish files the squash message's lines itself** (creator's hotfix publish-files-fixforwards, 4c532f3af, from land #34713 and Orc-Dan #34754; runtime #34768; ADR 0157). Each `FIX-FORWARD:` line the lead returned in the squash message is filed by the publish that publishes that squash, on every v5.5 team, as a finding on the published change by `squash-fix-forward`:
     - **Once.** It is filed under the findings lock, and a line already filed for that change (the same line, or the same file and description) is not filed again.
     - **Its fields come from the line's head.** The owner is the zone the head names in brackets, `orc` included. Without one, the owner is the zone that owns the file the line names. The severity is the head's `sev 1`, `sev 2` or `sev 3`, and 3 when it names none. The kind is a finding kind the head names, and `other` when it names none. The finding is then routed like any other.
     - **A line it cannot file waits.** It waits in `<team>/squash-fix-forwards.json` and is tried again at each later publish until it is filed.
     - Kong no longer files those lines by hand.

     The zone queues each fix-forward as its next work order, ahead of features, boundary findings first. An interface flaw against the spec is filed as a boundary finding, severity 1, and Kong warns each calling zone not to build on that interface until it is fixed; the squash still lands. Only a merge conflict (G6) or failing landing tests (G7) stop such a squash. Kong still fixes his doc, comment and misfiled-test findings in the review, as below.
   - Doc and comment findings never send the squash back. Bob, 2026-11-18 (`v2/DECISIONS.md` D574, production's record of creator #4750; sent here as creator #5157): "Only changes to code go back through the entire process." Kong's comment-integrity subagent fixes them in the same review. The fix must pass Stage 5 step 5's comment-only test, applied to the fix alone; a finding whose fix does not (a doc test, a Python docstring, a compiled snippet, a role text under `roles/`) is a code finding. A doc finding in a spec or rule `.md` (`docs/design/`, `rules/`) is not code (Stage 5 step 5), so it does not send the squash back either, but Kong does not fix it: his doc fix refuses them, and the finding is a fix-forward for the file's owner, recorded with `codeteam-land finding` once the squash is published (G8), as for a small-files breach below (Designer-CodeteamJJ, 2026-11-20, on Orc-Codeteam-jj #6598; fact 89e58db6; Orc's #6607, fact c1652585).
   - Misfiled tests never send the squash back either. Bob, 2026-11-18 (`v2/DECISIONS.md` D576, production's record of creator #4751 (A); sent here as creator #5181 and #5182): "Kong's test-mover helper moves a test Kong found in the wrong group during the same review, as a commit that only renames, moves or changes the group marker of test files. That delta keeps the work order's Stage 2 pass except for the moved tests, which run once in their new group. No rebuild of the rest, no second full review." Rule 11 carries the same rule: "Kong's test-mover moves a misfiled one during his review, and only the moved tests run again; the change is not sent back for it (Bob, 2026-11-18)". Kong's test-mover helper moves each to the group whose kind rule 11 gives it, in the same review, changing no assertion. Only the moved tests run again, in their new group, before Kong records his approval; a moved test that fails is a code finding.
   - Each of these fixes is a change on top of the squash, made in a request folder of its own on the squash's zone (made as an RWT is, Stage 1 step 1). Kong re-reads only his fix and, in the same review, records his approval against the change ID, the commit he reviewed and that fix. The fix is then folded in, keeping the change ID, and its folder is removed (`codeteam-land <manifest> fold <zone> --fix <request>`; §11, "Kong's fold"). The fold waits for no other request folder of the zone, and it moves no folder (§11).
   - The approval holds through the fold. The landing script keeps it when the squash differs from the commit the approval names by exactly his recorded fix, whatever the fix's kind, compared as §11 "Kong's fold" step 3 says, and the fold re-records it against the new commit ID at once, as an unchanged move keeps its approval (step 4); it decides this from the commits, never from a flag. Any other difference voids the approval, as now. A squash whose fix is not yet folded in waits for the fold before Nagatha takes it.
   - No rebuild follows: G1 and G4 do not run again (beyond the moved tests), G7 runs once at landing as for every squash, and Kong does not review the squash again in full.
   - If the review also has code findings, Kong still fixes his doc, comment and misfiled-test findings in the same review, the same way, and his fix is folded in before the squash goes back with the code findings alone; the rework starts from the squash with his fix. A doc finding in a spec or rule `.md` is the exception here too: Kong does not fix it, and it stays a fix-forward for the file's owner, recorded after publish (the doc findings bullet above). Nothing is held for the re-review (Bob, 2026-11-19, catalog 92244b4: "fixed in the same round"). Under review by fix-forward nothing goes back: his fix is folded in and the squash approved, and the code findings are filed forward after publish (the review by fix-forward bullet above).
   - A small-files breach is never a FAIL and never sends the squash back (Bob, 2026-11-19, catalog 92244b4). Kong edits no code, so he files it as a fix-forward finding for the owning zone (Orc-Codeteam-jj, 2026-11-19, #6357; fact 13759131).
   - Each finding Kong fixes is still recorded where the findings count reads it: fixed by Kong, or gone when a rework removed its lines.
4. A squash that comes back after findings is reviewed only for what changed since his last review (`ccwuji rereview`, §11). Any edit to an approved squash needs a new approval, except the two below: the change ID survives edits, the commit ID does not. The fold of Kong's own recorded fix keeps its approval (step 3). A new commit of the squash whose own patch is byte-identical to the approved commit's keeps its approval, whatever made it: a move by Stage 6 step 3, a hotfix's move (§22 step 5), or a re-squash that took in nothing new. The patch is the squash's diff against its parent, compared as Kong's fold compares (§11, "Kong's fold", step 3): without `index` lines and without the line numbers in hunk headers. The commit message is no part of it. Where `ccwuji rereview` answers this (its `same_patch`, §11, "A squash's change ID"), its answer is used. The fold re-records Kong's approval at once (step 3), so a squash moved after its fold is such a squash. The landing tool re-records the approval against the new commit ID itself (Bob, 2026-12-11, creator #31314 (2); §1 principle 7): no message goes to Kong, no model turn runs, and nothing waits for one. The keep runs forward only (Coord-land #29454 and #29624, from creator #29449): it holds for a commit made at or after the approval, by its commit time against the approval's recorded time, and never for one made before it, even with the same patch, since that is a commit Kong's newer approval replaced. A commit whose order against the approval cannot be read, its time or the approval's unreadable, keeps nothing either: G6, `land-change` and `approve` refuse it with exit 3 and save nothing. At aimodel on 12-10, a batch landed two squashes at commits Kong had already replaced, and one held `jin.toml` selectors its replacement had fixed, so G7 failed and sent back two other squashes. A commit that G6 already landed under its own approval is §8 step 4's case, and still publishes.
5. Approved: the approval itself tells Nagatha the change ID: `codeteam-land approve` sends her a READY (Tessera #17842, land's rider). With Kong's fix still to fold (`approve --with-fix`), the READY goes at once too, because approved with a fix is still approved. It says the squash lands once the fix is folded, and the landing holds it until then (step 3) (S-24). It waits for her next batch (Stage 5).
6. A zone may withdraw a squash that is out and is not on integration. The squash's change ID is retired (`jj metaedit`, not abandon); its content, the zone bookmark and the work above it stay on the zone, and its approval ends. Its `--fixes` entries carry to the zone's next squash, whose publish closes them. Kong is told, and Nagatha too if it was approved. The zone's next squash is a new change. A published squash is never withdrawn (Stage 7 step 4): its withdraw is refused, exit 5, with nothing recorded. The withdraw checks that the squash's commit is not on the base and writes its withdrawn record in one hold of §9's approvals lock, and runs no jj step under it, so a withdraw that waited for G8's hold of that lock finds the squash published (§8 step 4).
   - **A withdraw that fails part way** (land #24575, Orc-Codeteam-jj #24577). Once the change ID is retired, the squash is withdrawn, even if a later jj step fails: the withdraw keeps its withdrawn record, closes the review, carries its `--fixes` and tells Kong and Nagatha as above, then exits 1. A withdraw that cannot read whether the squash is still out has withdrawn nothing: its record, the review and the approval stay, and it exits 1. G8 holds that squash back through the record (§8 step 4), and the orchestrator settles it. So "its approval ends" applies only to a withdraw that happened.

## 8. Stage 5: Landing and integration tests

**Who:** Nagatha and the landing script. **Where:** the integration folder. One landing at a time.

**A landing is a batch** (Bob, 2026-11-17; rule 13). When Nagatha is free, she takes every squash Kong has approved that is waiting, as one batch, so the batch costs one integration test pass. A squash approved while a batch is landing waits for the next one, unless the batch's G7 has not started: then the orchestrator may add every approved squash that is waiting to it (`codeteam-land land-change --all`), under rule 13 (creator #20142, on Orc-Moot #18229). A squash the orchestrator holds (`codeteam-land land-hold <change> --because <reason>`, held with its whole set, §17) is not waiting until it is released (`land-hold <change> --release`), as the queue's hold is in SPEC v5.1:352 (S-108): no batch takes it, and a `land-change` naming it is refused. With one squash waiting, the batch is that squash and nothing below changes. A set (§17) lands whole in one batch, in its own order, and goes back whole, on a team whose history is `ccwuji` as on any (§17, "On ccwuji"). A hotfix (§22) is not a landing: it takes no place in a batch and waits for none.

**A squash that crosses no zone lands at once** (Bob, 2026-12-11, creator #31314 (3): the batch rule is about the cost of integration across zones, not about one zone's work or docs). A squash that is comment-only (step 5's test, docs-only included), or whose reach names no kit outside its own zone (step 2's rule, applied to its diff), is landed as soon as it is approved. Nagatha takes it with whatever else is approved and waiting, and waits for no squash that is about to be approved. It waits only for a landing already in flight (principle 4). The tool decides this from the squash's diff, never from a flag. Only a squash whose reach crosses zones may wait for one about to be approved, so that both share one G7 run (rule 13).

**Adding to a landed batch** (Coord-land #29985 and Orc-Codeteam-jj #29980, from Orc-Jin #29973). This covers the add that `land-change --all` makes before G7 starts:
- **Order.** Each added squash goes through G6 as step 1 says. It is merged onto integration after the members already landed, and the added squashes go in approval order among themselves. A landed member is never merged again, even when an added squash was approved before it (one G6 skipped earlier). A resolution that takes the later-approved squash's side (step 1) still goes by approval time, not by place in the merge.
- **Sets.** A set is added whole or not at all, in its own order (§17). A member that is not approved or is held keeps the whole set out of the add.
- **The docs stamp.** The add makes no second stamp. The landing's stamp (step 4) covers the published squashes owed on the batch's base, which has not moved since. The added squashes are owed only once they publish (step 4, "Each squash is stamped once"). An add makes the stamp only when the landing's own stamp failed.
- **While G7 is running.** The add is refused while the batch's G7 is running. The tool sees a G7 running only from the mark `g7-run` leaves in the landing record: the time it started, and that `g7-run`'s pid and birth. A mark whose `g7-run` is dead, whose pid another process now holds, or that names no pid counts as absent (§28 step 4; land's g7-started-pid). A G7 run by hand leaves no mark. So after an add, the batch's verdict comes only from a G7 that `g7-run` runs after the add, for the whole batch with the added squashes in its union (step 3). `land-verdict pass` is refused until then. No added squash publishes on a G7 that did not test it.

1. **G6, landing.** The script merges the batch's squashes onto integration in order, the order Kong approved them (for each, `jj new integration <squash> --no-edit`, then `jj bookmark move integration --to <merge>`), and puts the integration folder on the result.
   - **The zone's ZIT lock never holds a landing** (Bob, 2026-11-30, creator #22176 (1), from aimodel #21669: an approved squash was skipped twice while its zone ran ZITs for later work, and the machine sat idle for over 2 h).
     - The landing goes ahead while the zone runs ZITs or joins requests, since neither touches the squash: ZITs run in the ZWT, and a join moves the zone's bookmark above the squash.
     - G6 reads the squash's commit, and checks Kong's approval at that commit, when it takes the squash. It lands exactly that commit (the landing hold below).
   - **The zone's landing hold** (Orc-Codeteam-jj #24819, from land #24818 and Kong's severity 1 finding). For each
     squash, G6 first reads its commit and checks Kong's approval at that commit. An approval the squash kept through
     a move (§7 step 4) is re-recorded there, under the approvals lock (§9). This comes before the hold, because the
     landing-hold lock is always the last lock taken (§9). G6 then takes that zone's landing-hold lock and, under it:
     1. writes the squash into the landing record as a member of the batch;
     2. reads its commit again: a squash whose commit moved since its approval was checked is skipped, leaves the
        record and waits for the next batch;
     3. merges it onto integration.

     G6 then releases the lock. It holds the lock for those steps and around nothing else. A squash G6 skips or sends
     back leaves the record, as any member that leaves the landing does. So a zone's move after a publish never
     rewrites a squash G6 has taken, and G6 waits at most for one zone's rebase (§9 step 3). On a team whose
     history is `ccwuji`, it waits at most for the `ccwuji after-publish` call that moves that zone, and the
     re-squashes after it (§9 step 3).
     - **Why the approval is checked before the hold** (land, Orc-Codeteam-jj #25149). The read under the hold is
       what protects the merge: G6 merges the commit whose approval it checked, and from the record write on no move
       can rewrite it. A send-back or a withdraw made after the check is caught by G8's second read (step 4).
     - Nor does the zone's squash command, and neither waits for the other. A squash command never changes a commit: a rework, a fold or a withdraw makes a new one. Kong's approval names one commit ID, so G6 lands only a commit he approved (§7 steps 3 and 4). A send-back or a withdraw takes no landing lock. It drops the approval under §9's approvals lock, so it waits at most for G8's hold of that lock (the review read and the move, step 4), never for the rest of a landing. One made before G6's read keeps the squash out of the batch. One made after it and before G8's second read is caught by that read (step 4), and that member leaves the batch. One made while G8 holds the lock waits until origin has moved, and then finds the squash published (§7 step 3). Nothing falls between the read and the move. A withdraw also refuses once the squash is on integration (§7 step 6).
     - G8 still reads each member's review again before the move (step 4).
     - The ZIT run was for later work. Once the publish moves the ZWT onto the new origin (Stage 6 step 3), G4 runs again on the new zone tip before the zone's next squash (Stage 3 step 5).
   - **The record follows the ref** (Orc-Dan #30605, from shared #30597; Kong's pick). On a team whose history is
     `ccwuji`, `ccwuji land` can move integration and then refuse (folder-not-moved). Its error says whether the ref
     moved, did not move, or is unknown. The landing record follows the integration ref:
     - **Moved:** the squash is on integration and stays a member of the batch. G7 runs only once the integration
       folder is on that ref, so it tests the tree that publishes.
     - **Did not move:** the squash leaves the record, as a skipped squash does, and waits for the next batch.
     - **Unknown:** the script reads the integration ref and goes by what it finds.
   - **Copied Stage 2 records.** When landing copies test records under `land/stage2-records`, retention keeps up to
     200 folders in each of three separate families: G7 keys, batch keys and other request keys. A copy in one family
     never evicts another family's folders; the current folder is kept. This is separate from Jin's own evidence store.
   - **A record that loses members** (land's backout-clears-record, fbdfbef72; ADR 0172). When members are no longer on integration, as after a back-out, the record over the rest drops the old G7 evidence and is marked added, so `land-verdict pass` is refused until a `g7-run` covers the rest: no pass publishes a tree G7 never tested. While a live G7 holds the record, nothing is trimmed: `land-verdict` refuses, exit 5, naming the members no longer on integration.
   - Marked conflicted: that squash goes back to its zone and integration stays where it was before it; the rest of the batch goes on.
   - Conflicted only in `Cargo.toml`, `Cargo.lock` and shared list files (§20 step 4): never sent back to a zone, whatever the conflict, the same entry included (Bob, 2026-11-30, creator #22110 (2), #22158 and #22176 (2); see §20). Kong resolves it at landing, and the batch goes on with the resolved merge. If he cannot finish it, he approves the squash and passes it to Nagatha with the resolution, and she makes it at landing. On a team with approval by the landing tool, Nagatha makes it (§21 step 2). A squash that also conflicts in any other file goes back for that file, as above.
     - `Cargo.lock`: cargo regenerates it (`cargo metadata` or `cargo check`), never by hand.
     - `Cargo.toml`: both sides' changes are kept. Where both changed the same value:
       - a dependency's version takes the newer version that satisfies both (Bob, #22158);
       - a list, such as a dependency's features or the workspace members, takes both sides' items;
       - a dependency that one side removed and the other changed stays, with the change;
       - any other value takes the side under which the merge compiles (`cargo check`), or the later-approved squash's side when both do.
     - A shared list file: both sides' entries are kept, and an entry both sides added alike is kept once. Where both changed the same entry:
       - an entry that one side removed and the other changed stays, with the change;
       - otherwise the later-approved squash's version is taken, and the zone whose version was dropped is told.
     - The landing record names the resolution. G7 then tests the batch as it would any other.
   - Conflicted only in check receipts, under `validation/jin/` or `.jin/` (§11, "A conflict only on receipt files"; Orc-Codeteam-jj #28129 and #28148, from Nagatha #28116): never sent back, from Wuji 0.9.3. `ccwuji land` settles it itself once the repository lists its receipts (`ccwuji init --receipts 'validation/jin/**' --receipts '.jin/**'`, creator's setup; Orc-Wuji #27505). Each such file takes integration's version, or is removed where integration has none, and the squash lands (Wuji SPEC-land 01, ADR 0066 there). The squash Kong approved is not changed, and the landing record names the files settled. A squash that also conflicts in any other file goes back for that file, as above. G7 then tests the batch's tree and records its own receipts. On Wuji 0.9.1 nothing within the walls can settle it: `ccwuji commit-files` refuses when the conflicted squash is the first or only one landed, since no landing is then in flight (land #28147). So until 0.9.3 such a squash goes back as conflicted, and its coordinator is told that the conflicts are receipts only and that Wuji 0.9.3 settles them.
   - A squash that G6 skips (with no squash out) or marks conflicted holds back only the later members that depend on it: its zone's later squashes, its set partners (§17), and any squash whose diff needs its change. Every other member lands (rule 13; creator #20142, on Orc #9698 and #9829).
     - **One way only, at every gate** (Coord-land #42236; land's fail-verdict-keeps-sets, a9068ffce; ADR 0172). A member that leaves at G6, G7 or G8 takes out, transitively, every member that depends on it: its set partners and each squash cut `--with` it as head. A member leaving never takes out the head it was cut on, since the head does not need it. The rest of the batch landing again never re-stages a held squash (§7 step 5, §19).
2. The script runs CodeGraph on the integration folder and lists the batch's changed functions and the kits that call them.
   - A changed file in no zone's scope reaches no kit, except a `Cargo.lock` and a workspace `Cargo.toml` (below); a contract file adds its consumers' kits. Bob, 2026-11-21 (D615, creator #8297): "integration tests only the changed kit and the kits that touch it, never every kit".
     - **Which crates a `Cargo.lock` change reaches** (creator #43212; ADR 0180). A package changes when its entry, keyed by name, version and source, is added, removed or different between the base's lock and the tip's. A changed workspace package reaches its own crate. A changed external package, such as a version pin moved, reaches every workspace crate that depends on it in the tip's lock, directly or through other packages (`dan.testsel.cargo.lock_changed_folders`). When a reached package name maps to more than one crate folder, the lock reach includes every mapped folder. The reach is the kits holding those crates. G7 runs their integration group, since global rule 11 keeps unit tests out of an integration run (ADR 0183). Whether their unit groups also run, and where, is with Bob (Q-dan-dependent-units-3). Until he answers, the landing record names each reached crate that has no integration test as compiled only, so that gap is never silent.
     - **What a workspace `Cargo.toml` change reaches** (creator #43212; ADR 0180). A changed `[workspace.dependencies]` entry reaches each member that inherits it (`workspace = true`), and a changed `[workspace.package]` field reaches each member that inherits that field. Each such member is then a changed crate. A change the script cannot place on members, such as `[profile.*]`, `[patch]`, `[workspace.lints]` or the member list, is unplaced (below), never no reach. A pin change usually also changes `Cargo.lock`, and the union of both reaches runs.
   - **A `Cargo.lock` that cannot be read** (Orc-Dan #41501; ADR 0172). A tree with no `Cargo.lock` holds no Rust, so the lock reaches no kit. One that exists but cannot be read is a pick the script cannot make, so it is unplaced (below) and labelled a tool fault (§5 step 2, ADR 0169). Reaching no kit there would skip tests on a read error.
     - **A `Cargo.lock` the batch deletes** (Coord-land #42641, Kong; Orc-Dan #42645 and #42980; ADR 0173). A lock present at the base and gone at the tip, while the tree still holds crates, breaks the premise above: the tree still holds Rust, and the lock no longer says which crates changed. That too is a pick the script cannot make, so it is unplaced (below), never no reach.
   - **Crates, not zones** (Kong via shared #43848, Orc-Dan #43945; ADR 0188). A root `Cargo.toml` or `Cargo.lock` change reaches the test roots of the crates it names, as above, and no other test root of a zone that holds one of them. A zone the batch's own changes already reach keeps its own reach, and the crates add only theirs.
   - **An unplaced change never runs wide** (creator #43271; ADR 0181, which replaces the wide runs of ADRs 0172, 0173 and 0180). A full run costs the machine as much whether or not a fault line labels it. Bob's D615 above says "never every kit", and his 12-20 Jin guard stops a wide fallback before it runs. So:
     - G7 runs the reach of everything in the batch that the script can place, as usual. That includes the placeable changes of a file that also holds an unplaced table: the answer carries both the placed kits and the unplaced cause, and one unplaced table never drops the rest of its file's reach (Kong via shared #43848, Orc-Dan #43945; ADR 0188). A crate the change names whose folder no zone owns, the root package at `.` included, is unplaced in the same way: the crates the script can place still reach their kits, and the unowned crate is the unplaced cause (Coord-shared #51059, Kong; ADR 0252).
     - For the rest, the landing writes one §28 fault line naming the squash, the file and the table or cause. It sends Orc one REQUEST saying the same.
     - Orc names the kits that change reaches, or says it reaches none and why, with `codeteam-land <manifest> reach-answer <batch> <kit>...` or `reach-answer <batch> none --reason "<why>"` (land #43413; ADR 0182). The landing record keeps that answer.
     - G7's steps are fixed before Orc can answer. So a second, short G7 pass on the same tree runs the named kits' tests, and a failure in it is traced and sent back as any G7 failure is. G8 refuses the batch until that pass has run and passed, or the answer is `none`.
     - Only that batch's G8 waits for the answer, since a reach nobody tested must not publish. Joins, squashes, cuts and other zones go on, so nothing stops under ADR 0169.
     - No run that ccjin's guard would call a wide fallback is started to settle it.
3. **G7, integration tests.** Nagatha runs the integration tests once, for the union of the batch's changed functions. No slow tests. Nothing else lands meanwhile.
   - A combined-run step stopped by a signal, timeout or watch before any test ran is a runner fault, not a test failure: the record names the stop, blames no squash and leaves the batch whole for a fresh run.
   - Fail: each failure is traced, by file and line, to the zone that owns the failing code, and only that zone's squash goes back to it, with the same change ID and the failures. Integration goes back to origin (`jj bookmark set integration -r <origin> --allow-backwards`), the script merges the rest of the batch again in the same order, and the rest lands through G8 (Bob: "the rest lands through G8"). When the failing step is a compile or check step, the rest runs that step once more before G8, since a blame by file can name the wrong squash and leave the cause in the batch; if it fails again, it is traced and sent back as above. Test steps are not rerun (Bob, 2026-11-27, via creator #20149, on Orc-Moot #13797: a develop that did not compile was published). On a team whose history is `ccwuji`, the rest runs G7 again in full (§11, "What a publish runs"). G9 tests the new origin commit as Stage 7 step 1 says: when a landing since the last passing run changed product code or a validation test.
   - **On a team that tests through ccjin** (creator #28865, REQUIRED; Orc-Codeteam-jj #28867; Coord-land #28999). At tessera, G7 sent parity's squash back for a failure in a tessera-server check that ccjin marked flaky, though the squash changed only test strings that binary never compiles. The next G7 then answered that check from the failed receipt without running it. Three rules hold for G7's ccjin checks, before any failure is traced:
     1. **A `flaky` check runs once more.** A check whose run ends `flaky` (SPEC-jin §9: a test failed, then passed on ccjin's own rerun), where flaky does not count for it, runs once more on the same tree with `ccjin run --fresh <check>` before the verdict. That run's verdict stands: `proven` is a pass, and `failed`, or `flaky` again, is a failure, traced as below. There is no third run.
     2. **A failed receipt answers no verdict.** A receipt that records `failed` or `broken`, or `flaky` where flaky does not count, never answers G7 or a run made for its verdict: G7 again after a send-back, the base run and the one-out runs (§11, "What a publish runs"). Such a check runs again with `ccjin run --fresh <check>`. A `proven` receipt still answers, as it does everywhere else.
     3. **A squash is blamed only inside the check's cover.** A squash goes back for a failing check only when a path its diff touches lies in that check's cover: the set ccjin hashes for the check's receipts (SPEC-jin §6, `ccjin run`), which for a check with no `covers` is the whole repository. A landing set is blamed when any member's diff touches the cover, and then goes back whole (§17; Coord-land #29034): the rule decides whether the landing set is blamed, not which of its members leave. This holds for every route in this step, whether by the zone that owns the failing code, by a missing item, or by a changed line on the path. A failure that leaves no squash to blame is traced to no squash, and goes to the base run as the last bullet of this step says (§11, "A G7 failure traced to no squash"). It is not a failure that names no place, which §11 files to orc.
   - **A failure that names a missing item** (Bob, 2026-12-02, creator #23750, confirming creator #23616: htao published a develop that did not compile). Some failures are a compile or import error naming an item that cannot be found, such as Rust's E0425, E0433, E0412 or E0599, or Python's `cannot import name <X>` or `has no attribute <X>`. For such a failure, that item's name is first matched against the lines each batch squash's diff removes (`jj diff -r <change>`), as a whole word. Each squash with a removed line holding the name goes back to its zone with the failure by file and line (two or more if two or more match), whichever zone owns the file that failed, and the rest lands through G8 as above. Only a failure that matches no squash is routed by the bullet above or the one below. The error names the item the batch took away, so the squash that removed it holds the cause even when the file that fails is another zone's and no changed line lies on its path. At htao, G7 failed with E0425 at `crates/cli/src/check/settle_rule.rs:46`, "cannot find function `run_clippy_with_config_files_as` in crate `engines`". The batch's only squash, engines', had removed that function. cli had no squash in the batch, so the path tracing found nothing and the squash was published.
   - A failure in code whose zone has no squash in the batch (Bob, 2026-11-17, creator #4702; V55-BATCH-1) is read from the record, never by re-running parts of the batch: "The history tells you which squash holds the diff that caused the problem; there is no reason to waste time on a binary search." The failing test's file and line and the functions on its path (the stack, plus CodeGraph's callees of the failing test) are matched against each batch squash's diff (`jj diff -r <change>`). Each squash whose changed lines lie on that path goes back to its zone with the failure by file and line, two or more if two or more do, and the rest land through G8 as above. If no squash's changed lines lie on the failing path, nothing goes back, the whole batch lands through G8 (rule 13: "the rest of the batch stands"), and a fix work order goes to the zone that owns the failing code. The fix is forward, as at G9 (Stage 7 step 4), because a cause off the path is possible: a data file, a manifest or a constant the test reads. On a team whose history is `ccwuji`, the failing checks then run on the base, and the batch publishes only when they fail there too; when they pass there, a run with one squash out at a time finds the squash to send back (§11, "What a publish runs").
   - This tracing is G7's. A recheck of a batch outside G7 routes its own failures as the landing tool records them (S-104).
   - On a team with `[land.docs]`, G7 runs on the integration folder after the `[land.docs] after` step (v5.1 §7) has rebuilt the published copies in its working copy, so G7 tests them as they will be. Integration and the recorded positions do not move, and land-verdict restores those paths. The base gets the rebuilt output with the next G8, as the docs stamp does (step 4, D307) (S-106).
4. **G8, publish.** Pass: move origin to integration (`jj bookmark move <origin> --from <expected> --to integration`), once for the batch. The move is refused if origin is not where the script last saw it; then integration goes back to origin and the batch lands again from step 1. When ccwuji's refusal reports no found position, origin is unknown: integration goes back to the recorded base, the last position anyone verified, which loses nothing, and the next publish reads origin afresh (Orc-Dan #40919; ADR 0172).
   - Before the move, under the landing lock and then §9's approvals lock, the script reads each member's review again. It holds the approvals lock from this read until origin has moved, a wait inside `ccwuji publish` for one of Wuji's locks included (§11, "A held Wuji lock"), and around nothing else: on a ccjin team, the read that integration is proven runs before the lock is taken, and a refusal's resets of integration run after it is released. So a send-back or a withdraw falls either before this read, and that member is not published, or after the move, and finds the squash published (§7 step 3; Kong, Orc-Codeteam-jj #24316). A member is not published when, since it landed, it was sent back (§7 step 3), withdrawn (§7 step 6), or reworked (§7 step 1) and approved again at its new commit, and it has not been approved again at the commit that landed. A rework is refused once the squash is on integration, as a withdraw is, and so is an approval at any other commit whose patch differs from the landed one's (§7 step 1; ADR 0232). The rest of this paragraph is the backstop for a commit made by some other path, and for the time before that refusal is built. A rework not yet approved again leaves the approval at the landed commit standing, so that commit, approved and tested at G7, publishes, and the rework's work waits for Kong's review of the zone's next squash (§9 step 3's re-check). One approved again names the new commit, so the landed one no longer stands (tao #27457: a squash reworked and approved again after G6 landed it was published at its old commit; Coord-land #27611 and #27629). An approval re-recorded at a new commit whose `interdiff` against the landed commit is empty, as §7 step 4 keeps it, is no rework: the landed commit is still the approved work, so it publishes (Coord-land #28677). A new commit with any other difference, Kong's recorded fix included, is approved work the landed commit does not hold, and the member is not published. This holds on either history. A single landing is refused with origin unmoved. In a batch, that member and its set partners (§17) leave, integration goes back to origin, its zone is told, and the rest land again from step 1 and go through G8 without a second G7 (on a team whose history is `ccwuji`, with a second G7: §11, "What a publish runs"). When none is left, or none lands again, the publish refuses (S-104).
   - **The push** (Bob, 2026-11-22, #9948). Where the team's base is `develop` and it has a Backporter, and its landing runs through ccwuji (milestone 7), G8 is plain `ccwuji publish`: it pushes the base to the remote, then moves the local base. Nothing comes between the two, because no push of `develop` is ever held (§12, creator #7283), and only ccwuji pushes the branch its guard protects. Until a team's landing runs through ccwuji, its orchestrator pushes `develop` by hand after each G8; that hand push goes when the landing moves to ccwuji. `ccwuji publish --no-push` is for a repository whose published branch is itself the gated one, where a check must come between the publish and the push; that push then comes from the checker's own clone. The script runs it when the repository's git config `codeteam.publishPush` is `false`, which creator sets as part of the team's setup; unset, or any other value, means plain `ccwuji publish`. Moot set it until 12-09, and its `develop/1.1.x` on GitHub had not moved since 11-24, against the rule that no push of `develop` is held. Creator removed the setting, so moot's G8 is plain `ccwuji publish` (creator #29225, Orc-Moot #29215). A Backporter is untouched either way: it releases onto `main` from its own clone.
   - **The docs stamp** (`[land.docs] enabled`). G8 is v5.5's promote for v5.1 §7 (D307: "stamped once at promote from the levels landings recorded"), because the base moves here. After the move, the script makes one stamp, `docs-stamp-<hash>`, for every governed document owed a level since the last stamp. The levels come from the `Doc-Level` lines of the squashes published since then (read as `stated_stamp` reads them), else as v5.1 §7 judges them. Versions, dates and the `*_CHANGELOG.md` entries follow v5.1 §7. The first stamp after a gap catches up every squash published since the last one. The stamp is one of the tool's own cuts (step 6), so it skips review (R-25 item 1: by the tool's record and trailer). It reaches the base with the next G8, and a publish never waits for it (D307). A failed stamp is logged and tried again at the next G8 (Designer-CodeteamJJ, 2026-11-23, S-97, on Orc-Codeteam-jj #15149).
     - **On a team whose history is `ccwuji`** (Coord-land #26563), the stamp is made in the next landing instead. Wuji writes integration only inside a landing: `ccwuji commit-files` in the integration folder refuses when no landing is in flight (Wuji SPEC-cli 06, NotLanding). Once G6 has landed that batch, and before G7 (before G8 when step 5 skips G7), the script writes the stamp into the integration folder and commits it there with `ccwuji commit-files <paths> --message <text>`. No stamp folder is made and nothing is merged. So G7 tests the stamp with the batch, and the commit `ccwuji publish` pushes is still G7's tree plus its receipts (§11, "The evidence it records"). A back-out drops the stamp with the batch (Wuji SPEC-land 03), and a stamp dropped or failed is made again in the next landing.
       - **Each squash is stamped once** (D307; Coord-land #26735). The stamp's commit message ends with a `Docs-Stamp-Covers: <change IDs>` trailer, before `Made-By`, naming every squash it stamps. A squash that a covers trailer in the base's history names is not owed. So a stamp whose commit landed is not made again, even when recording the stamp afterwards failed. A stamp backed out with its batch is gone from that history, and its squashes are owed again.
       - **A hotfix's published row is owed too** (Coord-land #42859, ADR 0173). A row §22 step 4 or `accept-positions` writes is owed the stamp like a published squash, and the covers trailer names it by the row's change ID: its `Wuji-Change-Id`, or the commit sha when it has none. The docs seat's own commits and the tool's own cuts (`Made-By: codeteam-land`) are owed nothing.
5. **A comment-only squash skips G7** (Bob, 2026-11-13). The script decides this from the files, never from a flag. For each file the squash changes, it strips the comments from the squash's parent and from the squash, by the file's language, and compares what is left. A file in a language the script has no rule for is compared whole. If every file is identical after stripping, the squash is comment-only: after G6 it goes to G8 without step 3. In a batch, a comment-only squash adds no functions to step 3's union, and a batch of comment-only squashes skips step 3. A squash that changes only docs (`.md`) files is comment-only too, as in v5.4's docs-only landing, unless one of them is a `.md` file the code reads (the code exceptions below).
   - **This step's code exceptions.** These count as code, not comment, so a change to them means a normal landing: directive comments (a lint allow, a type-checker or formatter pragma, a shebang), Rust `///` and `//!` doc comments that contain code blocks (doc tests), Python docstrings on a team that runs doctests, Swift `///` doc comments with compiled snippets, and a `.md` file the code renders (in codeteam, the role texts under `roles/`: templates whose `{{name}}` slots need render-map entries, checked by render tests, so a change to one can break a test). On a team that runs no doctests, a Python file whose executable syntax tree, with its docstrings removed, is unchanged counts as comment-only (creator #20142, on Orc-Aimodel #18897). The list follows D412 (SPEC v5.4:61) with three differences: a new or deleted code file needs no entry, since the strip test above already finds it changed; the rendered `.md` file is added; and a Python docstring is code only where doctests run.
   - **Spec and rule `.md` files** (`docs/design/`, `rules/`) skip G7 like other docs: they are read as prose or copied by the install tool, and no test exercises their text, so G7 would prove nothing. A change to `.md` files only is a comment-only request (§4 step 5).
   - §4 step 5 uses these two lists and no other.
   - Kong's approval (G5) is still needed. The landing record says `comment-only: no build, no tests`. G9 tests the new origin commit like any other, under Stage 7 step 1's rule: when no landing since the last passing run changed product code or a validation test, no run starts, and the next run that does start covers this squash too.
6. **The landing tool's own cuts** (docs stamps, reverts, migration). On a v5.5 team each is a jj change that the landing script merges onto integration itself, after G8. It skips review by the tool's record and its `Made-By: codeteam-land` trailer, and it reaches the base with the next G8. A v5.5 team has no git landing queue for them: that queue lands on `refs/heads/landing`, which G8 never moves to the base (Orc-Codeteam-jj, 2026-11-25, on land #18050). The docs stamp is built this way; reverts and migration cuts follow in a later land order. On a team whose history is `ccwuji`, a cut is instead a commit the landing script makes in the integration folder with `ccwuji commit-files`, inside a landing, as step 4 says of the stamp: Wuji moves integration only through its landing verbs (Wuji SPEC-land 06), so no folder is made for the cut and nothing is merged. A zone's work lands only as a squash, by this stage.

## 9. Stage 6: After a publish

**Who:** the landing script; Nagatha for step 6; the loop for step 9's restarts. **Where:** the shared repository.

**The moves hold no landing lock** (Bob, 2026-12-01, creator #22757 (c)). Steps 2 to 4 move zones and folders after the publish has released the landing lock, so the next landing never waits for the moves, and the moves never wait for a landing. The two meet on one zone only, under that zone's landing-hold lock, which each holds briefly: G6 for one squash's record write and merge (§8 step 1), and a move for one zone's re-read and rebase (step 3). On a team whose history is `ccwuji`, a move holds it across the one call that moves the zones (step 3).
- **One per zone.** Each zone has its own landing-hold lock in the team's folder. It is neither the landing lock nor the zone's ZIT lock.
- **Always the last lock taken.** Nothing else is taken while it is held, so it never waits on a lock that waits on it.
  The one exception is a move on a team whose history is `ccwuji` (step 3). While it holds one zone's landing-hold
  lock, it takes the next zones' ZIT locks, without waiting, and their landing-hold locks. G6 holds one landing-hold
  lock at a time and takes nothing under it, so no wait goes round in a circle.

For a squash that moved with its zone, re-checking that its approval still stands (§7 step 4) and saving it at the moved commit take the team's approvals lock (`approvals.lock` in the team's folder, `team.dir`), held only for those writes, and by G8 from its second read until origin has moved (§8 step 4). Every step that drops an approval, or writes a review record that G8's second read reads, takes the same lock: a send-back and the drop of one (`sent-back-drop`, §7 step 3), a withdraw (§7 step 6) and a failed landing (§8 step 3). So a re-check never crosses a drop, and a sent-back squash is never saved as approved and landed (Orc-Codeteam-jj #23088 and #23192, on Coord-land #23087 and #23191, from Kong's check). A hotfix's moves (§22 step 5) run the same way. A zone's move still waits for two things, as step 3 says:
- its own ZIT run;
- a squash of its own that a running landing holds.

It never waits for its open request folders (Bob, 2026-12-28, via creator #62826, from Moot #62801, where 38 of 42 zones sat pinned after a publish). The zone moves, and every open request folder stays untouched where it was cut, its unjoined work kept. At its next join the folder's own commits are rebased onto the zone's newest commit (§5 step 2), as after a rework (§7 step 1); a clean rebase joins, and a real conflict between the request's edits and the moved zone is shown at that join, never resolved by the move.

**The moves record** (land's moves-fast-after-publish, and Kong's severity 1 finding on it; Orc-Codeteam-jj #24836
and #25149). A zone that is not moved stays in the moves record and is tried again at each pass (step 3). A zone Wuji
refused is the one exception: it is tried again only once something it was refused on has changed (step 3, "A zone
Wuji refused").
- **Written before the first move.** Before any zone moves, each zone the publish will move is written into the moves
  record as owed a move. Each zone's entry takes its result as it moves. So moves that stop part way, their process
  killed included, leave the zones not yet moved for the next pass.
- **A zone already on the base** (Orc-Codeteam-jj #29549, Coord-land #29611). A zone whose branch, and its folder's
  checkout when it has a folder, already has the new origin as an ancestor has nothing to move. When its squash out,
  if it has one, has the new origin as an ancestor too, and it is not the published zone, a published zone the record
  marks as not yet moved, or held, it is in no call and gets no value in the moves record. A squash out that does not
  yet have the new origin as an ancestor keeps its zone in the call, so the squash moves (Coord-land #29888, from
  creator #29868). If the record listed it, it leaves it as moved onto `<base>`, a change the run's NOTE reports. At
  codeteam-jj on 12-10, while the published zone waited on a held folder, the zones already moved with it were listed
  again at each pass and reported busy and moved in turn: 52 NOTEs. At aimodel the same day, zones whose squash out
  had already moved were left in each call and reported busy and moved three or four times in ten minutes.
- **One run of moves at a time.** A team runs one run of moves at a time: a publish's or a pass's. A pass that finds a
  run going leaves it, moving no zone and writing nothing into the moves record. A run's results never drop an entry
  another publish wrote meanwhile. Without this, a pass in another process moved zones that a publish's run was moving,
  and wrote `later` over them.
- **The moves by hand: `codeteam-land <manifest> zone-moves`** (creator #34322, Orc-Dan #34946; land's
  zone-moves-verb, c5c4867b1; ADR 0160). When the base moved outside a publish the landing tool made, as with a hotfix
  made by hand, creator or the orchestrator runs step 3's moves for every zone with `zone-moves`. It is a run of moves
  like a pass: it takes no landing lock, moves each zone onto the base as step 3 does (a zone whose replay conflicts is
  paused and its coordinator told), and prints `zone-moves: zone/<zone>: <decision>` for each zone. It holds to the
  bullet above: one that finds a run of moves going leaves it, moving no zone and writing nothing into the moves
  record. Any other caller is refused, exit 5, with the line naming who may run it, by `CODETEAM_SESSION` as §22
  step 1 has the hotfix command check its caller.
- **One NOTE per run of moves** (creator #28171, from moot #28091 and aimodel #26996; Orc-Codeteam-jj #29136; Coord-land
  #29258; creator #29586 and Orc-Codeteam-jj #29588, from Orc-Moot #29585). The move tells the orchestrator about a
  zone only when that zone's value in the moves record changes, never once per pass. That covers a zone put off (busy
  or held), a failed move, a refused one, and a zone moved after waiting in the record. A zone `later` on three passes
  in a row is one more such change. All the changes one run of moves finds, a publish's or a pass's, go to the
  orchestrator in one NOTE, grouped by outcome: each outcome (`not moved: <reason>`, `failed: <error>`, `refused by
  ccwuji: <error>`, `moved onto <base>`) once, with the number and names of the zones it holds, such as `zone moves:
  not moved: busy (38): a, b, ...; moved onto <base> (1): d`. A run with no change sends nothing. In a batch, each
  member's publish is a run: the first moves every zone the batch's calls name (step 3, "A batch"), so a later one
  sends a NOTE only for a value that changed since (Coord-land #29615). A zone left `conflicted` in place sends the
  orchestrator none: its coordinator gets one REQUEST per set of conflicted commits (step 3), and that is the one
  session that must act. A zone that moved with conflicts after waiting in the record is reported as moved, like any
  other, and its coordinator is told its conflicts as step 3 says. At moot on 12-10, one pass put 40 zones off as busy and sent 40 NOTEs, one per zone, where
  the order had asked for one NOTE per publish (creator #28171) and rule 7 asks for one message per event.

1. Tell the zones whose code, or code they call, the published squashes changed (the list from Stage 5 step 2). Lanes with a conflict are told as well.
   - **This NOTE never starts a coordinator** (creator #25036, Orc-Codeteam-jj #25037). The NOTE that a squash "changes
     your code or code you call" (`lib/dan/landing/publication/single.py:196`) reaches a coordinator whose session is
     running at once, as now. A coordinator whose session is not running gets it once its session runs again, and
     the loop never starts a session for it. The loop already holds the orchestrator's `all` this way
     (`v2/codeteam2/scheduler/runtime_tick.py:156`). The landing tool sends this NOTE that way, and the loop gives
     `codeteam2 say` the means to.
   - **Why.** A coordinator that is not running has nothing to do for this NOTE: the tool moves its zone (step 3), and
     G4 runs again before the zone's next squash (Stage 3 step 5). After moot's 13:35 publish on 12-03, the loop
     started 34 sleeping coordinators, one at a time, at load 165 to 220, only to read it. 17 of those starts lacked
     `request-lead`, and 9 still lacked it after the agent check's resume (SPEC-agent-check §1.3), so none of the 9
     could start a lead.
   - **Unchanged.** The move's messages (step 3), a conflict among them, and every other message to a lane start it
     as before.
2. Each publishing zone starts again at origin: its newer work is moved onto the new origin, as step 3 does.
3. Every other ZWT that is not running ZITs and has no squash in a running landing is moved onto the new origin, whether or not request folders are open on it (`jj rebase -s <first zone commit> -o <origin>`). Its next squash waits for G4 to pass again (Stage 3 step 5). A ZWT running ZITs is moved when they finish. Open request folders are left where they are and rebased at their next join (above).
   - **A squash in a running landing.** A zone with a squash that a running landing holds is moved when that landing
     lets it go. The landing holds the squash from when G6 writes it into the landing record, before its merge (§8
     step 1), until the squash publishes at G8 or leaves the landing: sent back, withdrawn, or failed by
     `land-verdict`. Like the two waits before it, this is not a refusal. The move stays in the moves record and is
     tried again at each pass.
   - **Checked under the zone's landing-hold lock.** Just before it moves a zone, the move takes that zone's
     landing-hold lock and reads the landing record again. It rebases the zone only when no running landing holds the
     zone's squash, and then releases the lock. It holds the lock for that read and that rebase, and around nothing
     else. The rest of the zone's move comes after: updating its folder, re-checking an approval under the approvals
     lock, and the messages. A read made once before the moves is not enough, because G6 can take a squash between
     that read and the zone's move. That is how the 09:23 and 10:12 breaks on 12-03 happened (land #24818).
     - **On a team whose history is `ccwuji`** (shared #26820). One call moves every zone that was not published at
       once: `ccwuji after-publish <published> --move <zone>...`. It brings each zone's folder in the same call. So no
       zone's hold can be shorter than its call.
       - **A zone with no zone folder** (Coord-land #29109, Orc-Codeteam-jj #29100) is in the call too. Its branch
         moves, and no folder is made. Wuji moves the branch of every zone the call names, and brings only the folders
         that exist (Wuji SPEC-cli 06). Its refusal is recorded and backed off as below. With no squash out, only
         its positions can change. At codeteam-jj on 12-09, zone/deck had no folder, so no move named it, and it sat
         a day behind main.
       - **A batch** (Coord-land #28524). A call names one published zone (Wuji SPEC-land 05). So a batch that
         published several zones makes one call for each of them, naming it as the published zone, and the zones
         that were not published go in one of those calls. A published zone is never among a call's `--move` zones,
         since Wuji would then replay its published commits again. The order of the calls does not matter. When a
         docs-only or request-only publish has no published zone, the call instead names each free zone with `--move`
         and no published-zone argument; if no zone is free, no call is made.
       - Zone by zone, before the call, the move takes the zone's ZIT lock without waiting, then its landing-hold
         lock, and reads the landing record again. A zone whose squash a running landing now holds stays out of the
         call and in the moves record.
       - Shared's blocking and nonblocking ZIT lock takers write a JSON holder record while the lock is held: `pid`,
         `command` (the shell-quoted process arguments), and `since` (Unix seconds). They truncate the file before
         releasing the lock; an unsuccessful nonblocking attempt leaves the existing record untouched.
       - It holds every lock it took across the call and the re-squashes after it. `after-publish` leaves a squash
         that is out on the old origin, and the re-squash remakes it on the moved zone with the same change ID, so G6
         must not take that squash meanwhile.
       - It releases those locks when the re-squashes are done. The folder widen, the approval re-check and the
         messages come after, as above.
       - Wuji is not asked to move one zone per call: the locks held across a call give what the hold is for, and G6
         waits for the call that moves its zone instead of one zone's rebase.
       - The call does not wait for a held Wuji lock beyond Wuji's own wait inside it, so the locks the move holds
         are never held through a wait (§11, "A held Wuji lock"). A refusal of the whole call because one is held
         leaves every zone of the call in the moves record for the next pass.
       - **A zone whose join lock is held** (Wuji 0.9.3; shared #28873, Orc-Codeteam-jj #28845). `after-publish`
         takes each zone's `join-<zone>` lock without waiting. A zone whose lock is held is left where it is, with
         its folder untouched, and the call moves the others and exits 3 for it (Wuji SPEC-cli 06). That zone stays
         in the moves record as `later` and moves at a later pass, as a zone whose ZIT lock is held does. Its holder
         need not be named.
       - **A zone Wuji refused** (creator #28711, REQUIRED; Orc-Codeteam-jj #28719 and #28745; Coord-land #29007).
         An `after-publish` exit 3 for a zone that is neither a held lock (above) nor a replay that conflicts is a
         refusal. The zone stays in the moves record as `refused`, with Wuji's text. Asked again with nothing
         changed, Wuji gives the same answer, so the zone is tried again only once one of these has changed since
         the refusal:
         - the positions the moves record keeps for it, which a new publish moves;
         - its squash's change ID;
         - that squash's commit.

         Until then each pass leaves it as it is. When the refused zone is the call's published zone, no
         `after-publish` call naming it is made until one of these changes. The zones that call would have moved wait
         with it, each keeping what the moves record holds for it, or `later` when it holds nothing (Kong #29030):
         Wuji's refusal of a call names its published zone and marks every zone in it, so asking for them in that
         call gets the same answer. `later`, `conflicted` and `failed` are
         still tried again at each pass. At moot on 12-09, `after-publish` refused every zone whose newest squash on
         origin was a jj-era one with no `Wuji-` trailers, and the move service asked again every 18 s (moot
         #56366-#56379).
       - **A zone Wuji paused** (Wuji 0.9.4; shared's wuji-094-pause and ccwuji-floor-094, #31233; land's
         paused-replay-files, Orc #31044). When a zone's replay conflicts, `after-publish` pauses the zone in its
         folder, part way through the replay. Shared gives a paused zone to the landing script as conflicted, never as
         failed or refused. The landing script then:
         - **tells the coordinator** in one REQUEST, as for any conflicted move. The REQUEST names the paused
           replay (its commit and the commit it is being replayed onto), the files in conflict, and the zone folder
           it waits in. A pause that holds receipts only says to settle each receipt there with `ccwuji resolve
           --actor <coordinator>`, which the zone guard allows in a zone folder (§8, "What an agent runs"), taking
           the base's version (§11, "A conflict only on receipt files").
         - **refuses the zone's squash, rework, fold and join** with exit 2 while it is paused. Each refusal
           names the paused folder and its files.
         - **does not try the zone again** at each pass. The zone moves on once its coordinator has resolved the
           pause in the zone folder.
   - **Why.** The landing's merge on integration has the approved commit as its parent. A move made meanwhile rewrites
     that squash onto the new origin, so jj holds two copies of one change. Abandoning the old copy, as jj's hint says,
     empties the landing. At 09:23 on 12-03 the move after the 51b98386 publish rewrote runtime's squash `nmkpuozn`
     under Nagatha's landing, and the abandon emptied it until runtime reverted that operation (land #24755, runtime
     #24738).
   - **Approvals.** §7 step 4's approval rule applies unchanged to a squash that moves once a landing has let it go.

   A joined request folder never holds its zone's move (Bob, 2026-11-23, creator #14925; it replaces Orc-Codeteam-jj's #14365, fact 21992ca0, and S-96). Its commits are on the zone, and a closed folder is never reused (§5 step 6), so the move goes ahead with it open, and its close removes it. A move is refused only when a commit it would move is already one jj marks as conflicted (`conflicts()` over those commits), or when the zone's tree already holds a `.jjconflict-*` path (Bob, 2026-12-01, creator #22242, from aimodel #21704; the squash refuses the same, §7 step 1). Such a zone stays where it was, and its coordinator is told the files to resolve. Those conflicts are in the zone's own commits, so it resolves them as the bullet below says, and the tool moves the zone at its next pass once none is left. A commit that is clean before the move and would be conflicted on the new origin does not refuse it (creator #23908: aimodel's training and data stayed on the old base after a 12-02 publish, where no folder could reach the conflict to resolve it). The move goes ahead, jj records each conflict in the commit that holds it, and the coordinator is told that the zone moved onto the new origin, with each conflicted commit and its files. The message says which happened: moved with conflicts, or not moved and why. A zone moves with its request folders open, after a publish as after a hotfix (§22 step 5).
   - **Resolving a zone's conflicts.** The coordinator starts a lead with the files, in a request folder cut from the zone (Stage 1 step 1). It cuts the zone's other requests after the fold: a folder cut before it would hold the conflict, and the fold would rewrite the commits that folder is built on (step 4). The lead resolves the files in its folder, on the zone's tip, commits the resolution, runs G1 for the files it resolved, as after a conflicted join (Stage 2 step 2), and joins. The zone's tip is then clean, and the older commits that hold the conflicts are folded into it with `codeteam-land <manifest> fold <zone>` (the next bullet), since no seat may run the `jj squash` that would resolve each in the commit that holds it (creator #26232). The zone's squash stays refused until no commit it takes holds a conflict (§7 step 1), and G4 runs again on the moved zone before it (Stage 3 step 5).
   - **Conflicts a later commit already resolves** (Orc-Codeteam-jj #24807, from creator #24804 (3) and aimodel
     #24610). Sometimes a later commit of the zone resolves the files in its own tree, so the zone's tip is clean and
     holds no `.jjconflict-*` path, while the older commits that hold the conflicts stay marked conflicted. The move
     and the squash still refuse such a zone, because they refuse any conflicted commit.
     - **The fold.** These commits are not resolved one by one. They are folded into the zone's tip with one step:
       `codeteam-land <manifest> fold <zone>`, which runs `jj squash --from '<oldest conflicted commit>::<tip>-'
       --into <tip>`. The seats may not run `jj squash` themselves, so the fold is the landing script's, like the
       join (creator #26232, from tessera #21210: zone sync's 30 conflicted commits under a clean tip could not be
       folded by any command its seat may run). The oldest conflicted commit is the oldest of the commits jj marks
       as conflicted (`conflicts()`), the ones the refusal counts. A commit whose tree only holds a `.jjconflict-*`
       path is not one: only the tip's tree is checked for those paths, and a clean tip holds none.
     - **In a request folder** (creator #26232, from mortar #10056: a join left 13 of 14 commits conflicted, and a
       resolution on top did not clear them). `codeteam-land <manifest> fold <zone> --wo <request>` folds the request's own
       commits, from the oldest conflicted one, into its last commit, the same way. Only the request's own commits
       are taken, counted from the same start as absorb's range (§4 step 4).
     - **The step refuses** when the tip, the zone's or the request's last commit, is itself conflicted or holds a
       `.jjconflict-*` path, naming the files to resolve first. It also refuses when no commit it would take is
       conflicted.
     - **Nothing that lands changes.** The tip's tree stays the same, and the zone lands as one squash anyway, which
       folds those commits the same way (§7 step 1). In a request folder G1's records stand. A folded tip whose tree
       differs from the old tip's only in jin receipt files is not a failure: the fold names those files and exits 0
       (Bob, 2026-12-08, creator #26919 A, from tessera #26853, where it exited 1 and still left the zone on the
       folded commit).
     - **When.** A zone's fold rewrites the commits the zone's request folders are built on. So it is made as a
       resolution is: before the zone's other requests are cut, or once its open folders have joined. The step
       refuses a zone, exit 3, while a request folder is open on the commits it would rewrite, naming the folders.
       It runs under the zone's ZIT lock and its landing hold (Coord-land #26239). A request's fold rewrites only
       its own commits.
     - **Who runs it.** For a zone, the coordinator, once the lead that resolved the conflicts has joined. For a
       request folder, its lead.
     - **The message.** When the zone's tip is clean, the move's and the squash's refusals say so, and name
       `codeteam-land <manifest> fold <zone>` with its commits. The coordinator is told once for a given set of
       conflicted commits, not at every pass.
     - **After the fold.** The tool moves the zone at its next pass.
     - **Into a squash that is out** (Bob, 2026-12-08, creator #26919 A, from tessera #26853; Coord-land #26938). A
       move can leave the zone's squash that is out conflicted, as the oldest conflicted commit, with the resolution
       above it. Folding into the tip would rewrite the squash out of its own change ID, so the fold's destination is
       then the squash: `jj squash --from '<squash>..<tip>' --into <squash>`, keeping the squash's message.
       - The squash keeps its change ID, so its record, its `--fixes` and its set membership (§17) stand. The zone's
         tip is the squash, and its tree is the old tip's.
       - The zone then squashes again, a rework under the same change ID (§7 step 1). Kong reviews only what changed
         since his last review (§7 step 4).
       - This holds for a squash whose approval does not stand at its commit: one sent back (§7 step 3), or one whose
         move voided its approval (§7 step 4). G6 never takes such a squash. A squash whose approval stands is
         refused as before (exit 5) until it lands or is withdrawn, since G6 may take it while the fold rewrites it.
       - As for every zone fold, it refuses while a request folder is open on the commits it would rewrite (exit 3,
         "When" above). It runs under the zone's ZIT lock and its landing hold.
     - Under ccwuji no commit holds a conflict: a conflicted join, move or squash makes no commit and lists the files
       (Wuji SPEC-cli 01, exit 1; SPEC-land 01). So the step goes with jj (§11, moving every team, step 7).
4. RWTs are not moved under a working agent. An RWT reaches the new origin when its lead joins the zone (Stage 2 step 2). A hotfix is the one exception: it moves every open request folder (§22 step 5). This step is about the moves after a publish. A join's rebase moves the folders whose working copy sits on the request's commits, such as a set partner's, as §17 step 3 says.
5. A folder moved from another workspace stays stale until a jj command in it updates it. `snapshot.auto-update-stale = true` makes any jj command that snapshots the folder update it; zone-tool reads with `--ignore-working-copy`, so its reads never do. Zone-tool therefore refuses to test a stale folder (exit 5), and the landing script updates a folder it moved before it tests that folder at G4 or Stage 2 (Coord-zonetool #20205, Orc-Codeteam-jj #20208).
6. **Review after landing** (Bob, 2026-11-14). The script asks Nagatha to review each published squash: her round after landing in v5.4 (SPEC v5.4: "Nagatha's rounds after landing"), once for each squash. She reads the squash and edits nothing. Each finding becomes fix work for the zone that owns the code, in the work orders step 7 gives. Nothing waits for her: the review is not a gate, and steps 1 to 5, the next landing and Stage 7 go on without it.
7. **Findings with no squash to fold into** (Bob, 2026-11-21, creator #8294). Two reviews find things in code that has already landed. One is the review after landing (step 6). The other is Kong's review of a team's v5.4 backlog when the team moves to v5.5: each zone's whole diff, recorded as `finding v54-backlog-<zone>`. Their findings become work orders as follows, and no other way:
   - **Comment and doc findings** are never a work order each (D574; §7 step 3). Neither review has a squash to fold the fix into, the review after landing included (S-81). So Kong cuts one docs-only work order per zone, his comment-integrity subagent fixes all of that zone's comment and doc findings in it, and Kong commits and joins it; the zone's next squash carries it with `--fixes` (S-83), since zone work lands only as the zone's squash (§8 step 6). A docs-only landing runs no build (§8 step 5). (Creator #20142 confirmed S-81 and S-83, on Orc #8806 and #9282.) A doc finding in a spec or rule `.md` (`docs/design/`, `rules/`) is the exception: it stays a fix-forward for the file's owner, as §7 step 3 says.
   - **Severity 3 code findings,** from either review: one fix-forward work order per zone per day holds all of that zone's severity 3 code findings from that day. It lands with `--fixes` for each finding it closes. Once every finding in that day's order has closed, a severity 3 finding that comes later the same day opens a second such order, since the landed one can take no more (creator #20142). A severity 3 finding is never sent to a zone as a fix-forward on its own.
   - **Severity 1 and 2 code findings** stay one fix-forward work order each.
8. **The live checkout follows the base.** On a team under §12's publisher step (codeteam-jj once it is on `develop`), it follows `main` instead: this step and step 9 run at each `codeteam publish`, on the commit `main` moved to, and not at G8 (§12, "The publisher's step is code", step 4). The team's live checkout (its manifest repository) is put on the published base, once per batch right after G8's move, when its working copy is clean: `jj new <base>` in a jj checkout, `git checkout --detach <base>` in a git-only one. On a team whose history is `ccwuji` it is `git checkout --detach <base>`, whatever `.jj` remains (§11 step 4 keeps `.jj` until step 8; Coord-land #27294). When the checkout holds `v2/bin/codeteam2` and the publish changed the loops' code, the codeteam2 loops running from it restart (kill, then ensure-loop with each loop's own manifest; no session ends): the team loops whose code changed, as R-8 has it (SPEC v5.2:95), decided by `restart_targets` (`lib/dan/landing/validation/restarts.py`). A change to a `.py` file under `lib/dan/` (outside `lib/dan/testing/` and `lib/dan/layers`) restarts the loops, the runners and the build queue alike, since all three load `lib/dan`; otherwise it counts `bin/codeteam`, `v2/codeteam2/`, `v2/bin/` and the retired `share/codeteam_launchd*` and `bin/land_v55/session/` paths as loop code. The runners and the build queue follow too, as SPEC v5.2:95 has them (S-53). When the checkout holds `bin/codeteam-land` and the publish changed the landing tool (`bin/codeteam-land`, the modules it loads, `lib/dan/` and the retired `bin/land_v55/` and `share/` paths, as `restart_targets` decides), every landing, recheck and validation runner whose program it is gets a restart request, on every team that runs it, wherever that team's manifest lives: the publishing team's runners and every other team's alike, each through a request in its own team's restart folder. Each restarts between jobs. Such a runner whose own manifest the publish changed (its team's `teams/<team>.toml` in that checkout) gets the same request even when the landing tool did not change: a runner reads its team from its manifest when it starts and keeps it until it restarts, and a change to a team's manifest is a change to that team (Orc-Codeteam-jj #23551, from land #23549: codeteam-jj's validation runner kept its team from before the ccjin switch after d28d248a published it). When it is codeteam's own checkout and the publish changed the build queue's code, the build queue's restart is requested. A publish that cannot tell what it changed (a first publish, or a diff it cannot read) owes every restart that applies. A dirty checkout on a detached head stays where it is and gets one NOTE naming its paths. A checkout that has the base branch itself checked out cannot stay behind: moving the branch under it leaves its index and worktree on the old tree, so it shows the inverse diff as staged. So before the move, the publish refuses, exit 5 with nothing moved, naming the checkout, when any worktree that has the base branch checked out, the team's live checkout included, holds a change the move cannot carry (Kong sev 1 via land's publish-checkout-sync, Orc-Dan, Coord-land #44018; ADR 0189). Such a change is either of these:
   - a tracked change, staged or unstaged;
   - an untracked file at a path the new base adds.

   Other untracked files move with it. The refusal holds only that publish, a §28 tool fault with one fault line: joins, squashes and other landings go on. A clean one moves with the publish. In Dan's normal and batch publish, it is put on the new commit right after the move, and the step checks that its HEAD, index and worktree match that commit, not whatever HEAD reads. This follow is the designer's reading (land #44480, Orc-Dan #44483), raised to Bob by creator #44489, and Bob has not ruled on it. It is separate from a sync inside `ccwuji publish` and from the direct `ccwuji publish-hotfix`, which wait for Bob through Wuji. An unstaged LFS file, smudged or holding its committed pointer, whose pointer the base keeps, is not a change: it does not hold the checkout back, and its content stays; a base that changes that pointer still holds it back (S-102 and its addendum). A failure becomes a NOTE, never a stop. The call is in the v5.5 publish, not in Stage 7's promote, which never runs on a v5.5 team (land #18111, `workcrews/land/ledger/reports/promote-moves-questions.md`; the call site, fact 241f1bf2; the restart condition, Orc-Codeteam-jj #18131 and #18132 on land #18130).
9. **Rapid reload** (Bob, 2026-12-01, creator #22623 (B)). Every publish, a hotfix's (§22) included, brings the live
   seats onto what it changed, right after step 8 has put the live checkout on the new base. A seat here is a session
   the loop has running, on any team that runs from that checkout. A lead or other subagent reads its files when it
   next starts.
   - **Scripts:** nothing to do. A tool or hook script runs from the live checkout on each call, so the next call runs
     the published code.
   - **Role text, rules and skills.** The tool renders the role files of each such team again, as the loop does when
     a manifest changes. It compares the files each seat reads for its role text, its rules and its skills, as they
     were before the publish and as they are after it. Each live seat with a changed file gets one message, `re-read
     your role: <files>`, naming each changed file at the path the seat reads it from. Nothing restarts for these.
     - Role text is the seat's rendered role file (`roles/<seat>.md` in the team's home).
     - Rules and skills are the files under `rules/` and `skills/` that the seat's `.claude` folder resolves to,
       links followed.
   - **Agent types, settings, MCP and environment.** A seat whose agent definitions, `settings.json`, MCP
     configuration or environment changed is marked for restart, with the time and the changed files, and told so in
     one message.
     - Agent definitions are the files under `agents/` that the seat's `.claude` folder resolves to, links followed.
     - Settings are its `.claude/settings.json`, hooks and permissions included, and its `.claude/settings.local.json`
       where that file carries the team's settings in a tracked `.claude` (§3; ADR 0266).
     - The MCP configuration is the MCP file the seat starts with.
     - Its environment is the manifest's `[env]` and what codeteam's launch script sets for the seat.
     - Each is compared by content, before the publish and after.
     - **Who compares settings** (runtime's restart-settings-compare, 084eb0efe; ADR 0266 amendment 1).
       - Runtime owns the one reader (runtime's settings-snapshot-export, a6f3e1547).
         `dan.runtime.seat_settings_digests(session, t, team) -> dict[str, dict[str, str]]` gives each seat's settings
         files, links followed, each with the sha256 of its content (`{seat: {path: sha256}}`).
         `dan.runtime.seats_with_changed_settings(before: dict, after: dict) -> list[str]` takes two such snapshots and
         returns each seat in `after` whose digests differ from its entry in `before`, so a seat new in `after` counts
         as changed and a seat gone from `after` is not named (runtime 2459ae87b).
       - Land's `after_promote` takes the snapshot before the publish moves the live checkout and again after. It calls
         both through `dan.runtime`. The program builds the runtime session and hands it to landing, since only the
         program joins implementations (house rule 3).
       - Loop's `restart-when-safe` writes each named seat's mark.
     - **Settings outside the repository.** The team-home copy a seat links to (copied from the team's Claude source
       and then kept) is not changed by a publish, so a publish never marks a seat for it. A change there is creator's
       setup, and creator marks the restart with `restart-when-safe`.
   - **The restart.** The mark never blocks work (creator #33603, Orc-Tao #33600): the seat goes on starting leads,
     and its running leads go on. Once every agent it started has handed back, the loop restarts it at the end of its turn,
     resuming its conversation (a session whose launch folder has moved starts fresh, from its handoff, §3). Queued
     mail does not hold the restart: it is delivered after.
   - **The deadline.** A seat not restarted one hour after its mark is restarted by the loop at the end of its current
     turn, whatever is running. Its leads end with it and start again in their own folders, which keep their
     committed work: the restarted seat's first prompt names each one (its work order and folder), and the seat
     starts a lead in each at once.
     - **The leads named** are the seat's open request folders whose lead had not handed back, from the landing
       records.
     - **Each is a new lead,** started from its work order in the folder its predecessor left. Its brief says the
       folder holds that lead's work (its commits and its snapshotted working copy) and points to the order's plan
       memory (§15 step 2). No lead's own conversation is resumed.
   - The deadline holds for every restart mark, whoever made it, a mark from `codeteam2 restart-when-safe` included
     (that command's restart still starts the session fresh). A mark already standing when this is built gets its
     hour from the loop's first run with this code. No mark stands longer than an hour and one turn: on 12-01, five
     of codeteam-jj's seats had shown `restart pending` since 11-30, in sessions started 11-20 and 11-21.
   - A failure becomes a NOTE, never a stop, as in step 8.

## 10. Stage 7: Full build and test

**Who:** alphaLLM. **Where:** its own clone.

**Quick validation replaces this stage** (Bob, 2026-12-17, creator #35570, answering the designer's #35320; ADR 0164).
Validation is redefined, and "all the RITs again as a safety net" goes.
- **The suite.** Once a tool ships its first version, its team writes a small validation suite that exercises the
  program doing its real job. Later runs show that it behaves the same, or that a change was intended.
- **The gate.** Quick validation, an hour at most, is the gate between `candidate` and `main`.
  - The team's manifest names its command in one line (Bob's example: `validate = "make validate"`). Creator sets it,
    as team setup. The line is a top-level key of the manifest, outside every table: `[land.validate]` is Stage 7's
    local validation tier, a table install, bisect and migrate read, and it stays as it is (Coord-land #35660).
    "Names `validate`" in this spec means this top-level line.
  - The orchestrator runs it on `candidate` before the candidate-to-main push (§12 step 3), and "records the result in
    the push message".
  - Nothing else runs it. Dan 1.x does this with rules and simple techniques and has no validation plumbing.
    Automatic promotion and real validation tooling are Dan 2.x's.
- **A hotfix** goes to `main` through the hotfix step (§12 step 6) without waiting for quick validation.
- **No RIT runs again.** Jin's proofs cover them.
- **Long runs** on released code are run by hand.
- **Benchmarking** is moot's own harness, an optional deep validation, wired in after moot's next release. No other
  tool has one.
- **When this stage stops.** On a team whose manifest names `validate`, Stage 7 starts no run and there is no G9.
  Steps 1 to 5 below, and every line of this spec about G9, hold only for a team that does not name it. Those lines
  are removed once every team names it.

1. Each new origin commit is sent to alphaLLM (or the team's local validation tier), except when every landing since the last passing run changed neither product code nor a validation test: then no run starts. A change to other tests already ran them before it landed (its ZUTs at G1, its zone's ZITs at G4), and a docs change needs none (Bob, 2026-11-20, creator #7311, item 5: "already ran their own tests at Stage 2", in v5.4's numbering). A change to comments only, in any file, is not a change to product code: it changes no behaviour, and comments are deprecated (global rule 15). The machine-read kinds are the exception and count as code: type and lint controls (`# type: ignore`, `# noqa`, `# pragma`), shebang and encoding lines, and tool directives (the comments skill's list). So a landing whose only code change is such comments starts no run, as a docs-only landing does (land c894345e4 and 77005681e; Kong via Orc-Dan #39200 and land #39202; ADR 0170).
   - **One commit per run** (creator #25764 (2)). A run tests its one commit to its end. Nothing moves the validation clone while the run is going, and a newer origin commit waits for the run to end (step 2). On 12-07, tessera's develop moved the clone to 7b032cbf1 at 12:31, during the 694a388da run.
   - **Validation takes the host's queue** (Bob, 2026-12-23, via creator, Q-dan-validation-slots: "throttle validation"; ADR 0204, which replaces D614's place outside the queue). Every automatic validation run and every land-check, on a local or a remote tier, takes its allocation from the capacity queue of the host it runs on (`zone/docs/build-queue.md`). That host's one budget serves Dan 1.x and 2.x together. The queue's concurrency and reservations stay, and there is no machine-wide lock: suites run side by side up to the budget. The run takes one allocation, and every tool nested in it inherits that allocation, so no nested call asks for another. The run's record keeps its queue wait apart from its run time. A run never starts outside the queue: when the queue cannot give it an allocation, it waits or reports, and there is no unqueued fallback.
2. If 3 jobs are waiting, the 2 older ones are dropped and the newest is tested.
   - **`validate-run` by hand only reports** (Orc-Dan #41085; ADR 0172). The runner validates each new tip by itself, so a hand run of the same tip would check the same inputs twice (global rule 10). `codeteam-land <manifest> validate-run` names the runner's holder and its state, the last commit it validated with that run's result, and whether the base's tip is still due, and exits 0, since nothing failed.
3. **G9.** Full build, then the tests between zones (every RIT) and the validation drive, run side by side. A zone's own tests (its ZUTs and ZITs) are not run again here: they ran at G1 and G4 before its squash landed (Bob, 2026-11-20, #7586: objective tatertot 6.3, `25-PLAN-test-economy-2026-11-20.md` decision 2 (b); rule 11: "A RIT should not have to run ZIT"). The validation runner's list holds this. On a team that tests through ccjin, G9 runs every check at levels `integration` and `validation`, and a receipt answers each unchanged one. Each level's run carries the team's environment for its own group (`CODETEAM_TEST_GROUP=integration` for the first, `validation` for the second), with the validation tier's `remote_env` on top. It runs no check at any other level, whether unit, zone or a level no gate here runs, fresh or not: such a check is its own gate's or its own runner's (SPEC-tatertot-stage5 §2, G9; creator #23909 (b)). A ccjin team whose validation tier is remote runs the tier's own suite there instead, holding no receipts, until G9 can bring receipts back from a remote host (SPEC-tatertot-stage5 §2, G9; creator #24040).
   - **Nothing selected** (Orc-Dan #40846; ADR 0172). A G9 that selects nothing to run, as on a team with no `[land.validate]` suite, records no checks. That is never a failure and alerts no one, as a level that lists no check is not unproven (step 4). Nor is it a pass: `codeteam promote` still refuses a commit with no passing G9 (§12 step 1). There is no default suite: a root `Cargo.toml` gives none, since a crate's own unit tests are not run again here.
4. Fail: fix forward. `jj bisect run --range <last pass>..<failed>` names the squash that broke it, and a fix work order goes to its zone. Origin is never rolled back. Only a real failure (step 5) does this.
   - **A hang** goes instead to the zone that owns the step that was running when output stopped, since the log is the only evidence of what hung, with a NOTE to the zone of the squash the bisect named, since that squash may be what made the step hang.
   - **A package finding** stays with the zone of the squash the bisect names, with a NOTE to the zone that owns the package's path (creator #20142, on Coord-land #14850 and Orc #14902).
   - **A run that did not finish is no finding** (creator #25764 (1), a bug stopping tessera; Orc-Codeteam-jj #25784). Only a check that ran and failed is a finding. A run may end broken or capped, or with a check broken because ccjin found `covered code changed during the run`. That run files nothing for what did not finish, and nothing is bisected for it. It runs once more on the same commit. If the rerun ends the same way, creator gets one NOTE naming the commit and both logs. Such a run never counts as passed. A hang keeps its own route (above). Tessera's validation#31 and #32 were filed from such runs, and two coordinators spent turns on them.
   - **A check left unproven** (creator #27519, Coord-land #27531). On a team that tests through ccjin, a G9 run that ends with any integration or validation check still unproven has not finished for that check. It records the result `unproven`, naming those checks: not a pass, not a failure, and no finding. It runs once more on the same commit, as above, except on a Jin 2.0 team: there validation proves once, since an unproven Jin answer on unchanged inputs gives the same answer again (global rule 10), and a Jin tool fault leaves the commit due at the next tick anyway (land c894345e4; Kong via Orc-Dan #39133; ADR 0170). If the rerun leaves a check unproven again, creator gets the one NOTE, and the commit is not due again until origin moves. A level at which `ccjin status` lists no checks has nothing to prove and is not unproven. When the `ccjin status` read after the runs cannot be read, or reports a problem, no verdict was read at all: the run records `error`, as that read before the runs does, and is tried again as a run that could not run, with the receipts the runs made already kept (Coord-land #27650).
5. **Load failures are not findings** (Bob, 2026-11-20, creator #7311: "v5.5 must never loop the way codegraph did today"; on codeteam-jj and every v5.5 team). Before anything is filed for a failed test (`open_validation_finding`):
   - **History first.** If the test passed at an earlier validated commit and no landing since touched the test or the code it covers, it is a load failure: nothing is filed and no REQUEST is sent; it is appended to `land/load-failures.jsonl` with the test, the commit, the run's seconds and the load average.
   - **Else one rerun.** A failed test with no such history is run once more, alone, after the suite ends. Pass: a load failure, as above. Fail again: a real failure, filed as step 4 says.
   - **Bisect probes too.** A test that fails in one of step 4's bisect probes is sorted the same way, history first and then one rerun, before that probe counts as bad (creator #20142, on Orc #7609).
   - **Never a hold.** Load failures never hold a promote: a run whose only failures are load failures counts as passed.
   - **The third load failure** of a test sends its owning zone one request, the only one ever for that test: remove its dependence on time (rule 11: a test proves an outcome, never how fast), for example by waiting on the event rather than a clock. Later load failures of that test go only in the log.

## 11. Settings

**Switching the flow on** (runtime #33198, Orc-Dan #33202; ADR 0149). `[land] enabled = true` turns the landing on,
and a landing team runs this flow. The `[land]` key `v55` may be left out. When it is absent, it takes `enabled`'s
value: true when `enabled` is the TOML boolean `true`, so a landing team runs v5.5 (Kong via shared #34535, Orc-Dan
#34538; ADR 0155). A `[land]` table with
neither key has the landing off, so it runs neither flow, and so does a manifest with no `[land]` table. The shared
reader is `dan.manifest.landing.land_v55`. Land
(`lib/dan/landing/shared/records.py:90`) and runtime read the key the same way, through that one reader. So `[land] enabled = true`, the last
`migrate` step of SPEC v5.1 §11, now moves a team onto v5.5.
- **v5.4 landing no longer exists** (Coord-runtime #40923, Orc-Dan #41263, Coord-land #42236; ADR 0172; it replaces
  ADR 0155's keep of v5.4 on an explicit non-true `v55`). v5.5 is the only flow. A team with `[land]` enabled runs it
  whether `v55` is `true` or absent. `v55 = false`, or any other value that is not `true`, is refused when the manifest
  loads: one line, `v5.4 landing no longer exists`, and exit 5, land's code for a setup it refuses (as promote's
  refusal of a manifest with no `[branches]`), with one §28 fault line. A refusal at a restart names the refused team on
  one line. The key is optional: `init` stops writing it, and creator drops it from the manifests when next touching
  them (team setup).

**jj's settings, until the jj removal.** On a team with jj history, the settings below lived in a config file in the team folder that JJ_CONFIG pointed to, never in jj's user or repo config. Every jj call, the scripts' and the agents' own, ran through one jj wrapper first on the sessions' PATH. The wrapper set JJ_CONFIG and, for jj only, an XDG config folder inside the team folder, because jj writes each repository's config under that folder on every command. A team with `[land] history = "ccwuji"` gets no wrapper on its sessions' PATH. Once the jj removal publishes (step 7), no call sets JJ_CONFIG or a team XDG config folder: ccwuji reads neither, and no tool needs the config file or passes it on (shared #28626, from Kong's approval #28625; designer #28578). Milestone 7 ends with no `.jj` folder, jj wrapper or `JJ` path left (milestone 7, fact 2bc1afbf; creator #25933; PLAN-finish-wuji-2026-11-27 step 6; Orc #10765, Kong on b9d0e423). No session sets JJ_CONFIG in its environment.

```toml
[snapshot]
auto-update-stale = true
auto-track = "<source paths only>"     # build output is never snapshotted
max-new-file-size = "16MiB"            # above jj's 1MiB default: ccjin receipts pass 1 MiB

[fix.tools.<formatter>]                # one per language; formatting stops being a review finding
command = ["..."]
patterns = ["glob:'**/*.<ext>'"]
```

Every build output folder (`.build`, `target`, `cargo-target`, `DerivedData`, `node_modules`, `.codegraph`) is in `.gitignore`.

**A team whose history is `ccwuji`** (PLAN-finish-wuji-2026-11-27 steps 5 and 6; Wuji develop ba3a9cfc). Code Chi Wuji
replaced mr, with no second name: every call is `ccwuji <verb>`, and `mr` and `[land] history = "mr"` are gone.
- **Exits.** The landing script reads Wuji's exits as Wuji SPEC-cli 01 ("Exit codes") gives them: 0 done, 1 a
  conflict with the files listed, 2 usage or configuration, 3 refused, 4 busy, 5 git or the disk failed.
- **A held Wuji lock** (moot #28018, creator's hotfix 40c680c9; shared #28097, Orc-Codeteam-jj #28099). A refusal
  because another operation holds one of Wuji's locks ran nothing. On Wuji 0.9.1 the op-log lock refuses so after
  Wuji's own wait of about 10 s (exit 5), and the folders and join locks refuse at once (exit 4). The landing script
  makes such a call again until the lock frees, up to the team's deadline for that wait (§28 step 3), and says once whose lock it
  waits for.
  - **Never under a codeteam lock.** No step waits so while it holds one of codeteam's own locks (the folder lock, a
    ZIT lock, a landing-hold lock), since every step that needs that lock would wait behind it. A cut, a ZIT run and
    the zone folder's first-use add let their locks go before each wait and take them again for the next try (§4
    step 1); a squash and a fold do the same. A move leaves the zones of its call for the next pass, or on Wuji
    0.9.3 only the zone whose join lock is held (§9 step 3).
  - **G8 is the one exception.** It holds the approvals lock from its second read until origin has moved (§8 step
    4), and `ccwuji publish` is that move, so G8 waits inside it. What queues behind it (a send-back, a withdraw, an
    approval's re-check after a move) only waits, and the wait always ends: a Wuji lock is held only inside one
    `ccwuji` call, and no `ccwuji` call waits for a codeteam lock. Letting the lock go would mean reading every review
    again after each wait, and a send-back in the gap would take the batch back through G6 and a second G7.
- **What an agent runs** (Coord-hooks #26064, Orc #26065). The verbs the v5.5 agent files give a lead under jj, by
  their ccwuji names: `ccwuji save` for `jj commit`, `ccwuji absorb` for §4 step 4's absorb (under jj, `codeteam-land absorb`), `ccwuji resolve`,
  and the reads `ccwuji status`, `ccwuji log`, `git diff` and `git log`. A read takes any of its flags, `--actor`
  included, since on a read `--actor` only filters. `ccwuji snapshot` is the end-of-turn hook's. Every other verb
  moves a branch, a folder or a record (`join`, `need`, `folder`, `squash`, `withdraw`, `land`, `publish`,
  `back-out`, `evidence`, `init`, `guard` and the rest) and is the landing script's, run through `codeteam-land`.
  The join is one of these, though Wuji SPEC-cli 01 lists it as an agent verb, because Stage 2 wraps it: G3's wait
  for the ZIT lock, and G1 again when the request moved (§5 steps 1 and 2). So the zone guard refuses those verbs to
  agents, and refuses `--actor` on any verb that writes, with one exception: `ccwuji resolve` keeps `--actor` in a
  folder whose Wuji record is of kind zone, where the coordinator settles a paused zone (§9 step 3; Coord-hooks
  #33204, creator #32839). `save`, `absorb`, and `resolve` in any other folder still refuse it.
  - **Only the integrator lands and publishes** (Bob, 2026-12-10, via creator #30157, decision 2 of the Dan gap list;
    the charter's always-true 4; Orc-Codeteam-jj #30207). `ccwuji land`, `ccwuji publish` and `ccwuji publish-hotfix`
    are refused to every session but the integrator's: the manifest assistant whose agent is `integration-builder`.
    Its subagents are not exempt. The `codeteam-land` steps that run them (G6 to G8) are the integrator's too. The
    charter's two exceptions go through `codeteam-land` only, never the raw verbs:
    - the orchestrator's `land-change --all` before G7 starts (§8, "Adding to a landed batch");
    - the hotfix, for creator and the orchestrator (§22).
- **A squash's change ID** (Coord-runtime #26069). The change ID that names a squash (§2; §7 steps 2 to 6) is the
  value of its `Wuji-Change-Id` trailer. Wuji keeps it on every remake of the squash while it is out, and the zone's
  next squash after a withdraw or a publish gets a new one (Wuji SPEC-land 01, "Change ID"), just as jj keeps a change
  ID through edits. The commit ID changes on each remake, so an approval is still recorded against both. Where §7
  step 4 and Stage 6 step 3 compare a squash with the commit Kong approved (`jj interdiff`), the landing script uses
  `ccwuji rereview <approved> <new>`. A Wuji change ID or unique prefix resolves against both zone squash refs
  (`refs/wuji/squash/<zone>`) and request squash refs (`refs/wuji/request-squash/<zone>/<request>`); it must name one
  unique squash.
- **Kong's fold** (§7 step 3). Kong's fix folder is a request folder on the squash's zone. The fold puts that fix,
  and only it, into the squash that is out, keeping its `Wuji-Change-Id`. Work joined to the zone since the squash
  stays out, as with `jj squash --from <fix> --into <squash>`: Kong has not seen it, and it may not have passed G4.
  `ccwuji squash <zone>` remakes the squash from the zone's whole tip and would carry that work in, so the fold
  uses `ccwuji squash <zone> --fix <request>` (Wuji ADR 0050, SPEC-land 12; step 1 below). Kong names his fix by
  its request, since a fix folder may save more than once: `approve <change> <reviewed> --with-fix <fix request>`.
  - **What `--with-fix` records** (Coord-land #29145). Beside the approval, it records the fix request's name, the
    request's tip commit, and the fix's diff from the request folder's start commit to that tip. That diff is the fix
    Kong re-read (§7 step 3). It leaves out the zone work joined since the squash, which the folder started from.
    Step 3 compares the squash with exactly that diff. A save to the fix folder after the approval is not in it, so a
    fold that carries one voids the approval, as any other difference does.

  The landing script folds the fix, never Kong with a ccwuji verb (What an agent runs):
  1. The fix's request joins the zone. It joins with no G1 and no G4, since step 3 says no rebuild follows; only
     the moved tests run, and they ran before Kong approved.
  2. `ccwuji squash <zone> --fix <request>` remakes the squash from what it carried plus the fix, with the same
     `Wuji-Change-Id`. Wuji first puts the zone's commits in order, the taken ones first, and the zone's tree does
     not change. Wuji refuses a squash already in a landing batch. That never happens here, since G6 holds a squash
     whose fix is not yet folded (§7 step 3).
  3. Wuji carries no approval over to the new commit. The fold keeps Kong's approval when `git diff <approved> <new>`
     is the recorded fix (Coord-land #29342). The two are compared without their `index` lines, whose blob hashes
     name whole files, and without the line numbers in their hunk headers. What must match, byte for byte, is the
     rest: the same files, and in each hunk the same changed lines and context (Coord-land #29396). So a fix that only
     moved, because lines above it in its file changed, through a move or through zone work joined before the fix
     folder was cut, is still exactly the fix, as `jj interdiff` read it. A change inside a hunk's context is not.
     `<approved>` is the commit the approval names: the one Kong reviewed, or the one an unchanged move re-recorded
     it against (§7 step 4), so a move before the fold keeps it. The fold then re-records the approval against the new commit, so a move after the fold is an unchanged move
     and keeps it too. Any other difference voids the approval, and Kong reviews the squash again (§7 step 4).
     `ccwuji rereview` answers only whether a patch is unchanged (its `same_patch`): its lines are a range-diff that
     carries the commit message (Wuji SPEC-land 02), so they are never compared with the fix. G6 records `approval`
     evidence for the commit it takes, as "The evidence it records" below says.

  The fold waits for no other request folder of the zone (Coord-land #29342). None is built on the squash, a ref Wuji
  remakes, and `--fix` leaves the zone's tree as it was and replays each open folder at its next join, as after any
  zone move (Wuji SPEC-land 12). So a folder open during the fold joins as it would after the fix's own join, and
  runs G1 again when its join answers that it moved (§5 step 2). §7 step 3's wait "until no request folder is
  open on the squash" is jj's, whose fold rewrote the commits those folders sat on.
- **The evidence rule** (Bob, 2026-12-07, creator #26146, answering Q-ccwuji-evidence: "(b), plus a mechanical proof
  for comment-only batches"). Wuji's land and publish refuse, exit 3, when the repository's Wuji config has no
  evidence rule (Wuji SPEC-land 10; ADR 0031 there). So when the landing script has `ccwuji init` set a team's
  repository up, it writes the team's rule. Land requires `approval` (Wuji ADR 0031, from creator #7777). Publish
  requires any one of three names, which Wuji's rule cannot yet say (the publish rule below, in step 1's list):
  - what proves a normal publish: `ccjin-proven` on a team that runs ccjin, and `g7-passed` on a team that does not
    (on 12-07: bench, ccvcslib, codegraph, forge, fulcrum and tao). No team waits on a ccjin rollout;
  - `comments-only`;
  - `g7-no-new-failure` (Bob, 2026-12-07, creator #26182; What a publish runs, below).

  The rule the script writes is the same on every team, and names all four: `ccjin-proven|g7-passed|comments-only|g7-no-new-failure`
  (shared's setup-publish-rule-both, e40de12fe; Orc #32165, Kong #32284, Orc-Dan #32286). Which proof a team gives is
  decided where it is recorded (the evidence it records, below), not by the rule. So a team that adds `jin.toml`
  after its setup publishes on `ccjin-proven` with no rewrite of its rule, which `ccwuji init` could not make without
  `--replace`.

  A hotfix publishes through Wuji's own hotfix rule (`ccwuji publish-hotfix`; Wuji SPEC-land 11, ADR 0048 there), so
  the script writes it with `--require-hotfix hotfix-tested`.
- **The evidence it records** (`ccwuji evidence add <name> <commit>`, with an empty detail, so a second record for the
  same commit is Wuji's "already done", exit 0):
  - `approval`, for each squash commit G6 takes, once G6 has checked the approval at that commit (§8 step 1), before
    `ccwuji land`;
  - `ccjin-proven`, on a team that runs ccjin, for the commit `ccwuji publish` would push, once G7 has passed with
    ccjin on its tree, before `ccwuji publish`. That commit is G7's receipts commit, which adds only `validation/jin/`
    to the tree G7 tested (SPEC-tatertot-stage5 §2, G7 and G8);
  - `g7-passed`, on a team that does not run ccjin, for the commit `ccwuji publish` would push, once the team's own
    G7 has passed on that commit, before `ccwuji publish`;
  - `g7-passed` on a team that runs ccjin too, when `g7-run` could not run at integration's tip because of a tool
    fault, and G7 was run by hand and passed (house rule 3, §28 step 2; creator #36400 item 1, required; land's
    verdict-accepts-by-hand, Orc-Dan #36512):
    - The integrator first records the hand run:
      `ccwuji evidence add by-hand-g7 <tip> --detail "<the tool fault>" --file <G7's output file>`.
    - `land-verdict pass` reads `ccwuji evidence list <tip>`. It prints
      `G8: pass from by-hand G7 evidence (by-hand-g7) at <tip>: g7-run could not run (<fault>); output <file>`, then
      records `g7-passed` on the tip in place of `ccjin-proven`, since ccjin proved nothing.
    - With no such record, it refuses as before. A record without the fault or the file is refused, exit 3, naming
      the command that records it whole.
    - A G7 that ran and failed, with result IDs saved and no `g7_tested`, is never passed by hand. A run that could
      not finish saves no result IDs, and may pass by hand.
    - A publish resumed after its bookkeeping stopped accepts the same whole record;
  - `comments-only`, for the commit `ccwuji publish` would push, when §8 step 5's check, run on the whole diff from
    the base to that commit, finds only comments and docs. This is a check, not a skip: a batch with any code change
    runs G7 and needs the first name;
  - `g7-no-new-failure`, for the commit `ccwuji publish` would push, when each check that failed in that commit's G7
    fails on the base too (What a publish runs, below);
  - `hotfix-tested`, for the hotfix's commit, once its own checks (§22 step 3) have passed, before it publishes.
  - Wuji never removes a record. What lands and what publishes is still decided by G6's approval check and G8's
    second read of the reviews (§8 steps 1 and 4).
- **What a publish runs** on a team whose history is `ccwuji`, so that each publish carries one of those records:
  - **A batch landed again less a member** runs G7 again on its new tip, since its code changed: after a G7 failure
    sent a squash back (§8 step 3), in place of rerunning only the compile and check steps, and after G8's second
    read took a member out (§8 step 4), in place of going through G8 with no second G7. If that G7 fails, it is
    traced and sent back as §8 step 3 says.
  - **A hotfix** runs only its own checks (§22 step 3) and records `hotfix-tested`. The next batch's G7 covers it:
    step 3's union takes in the functions each hotfix published since the last G7 changed, and that G7's record
    proves the next publish.
  - **A G7 failure traced to no squash** (Bob, 2026-12-07, creator #26182, answering Q-ccwuji-offpath). When §8 step 3
    finds no squash's changed lines on a failing path, the landing script runs the failing checks on the base as it
    stands, the commit the publish would move from. It answers each from ccjin's receipts for that commit where they
    exist, so often nothing runs. A receipt that records a failure answers nothing, and that check runs fresh (§8
    step 3, "On a team that tests through ccjin", rule 2). Then:
    1. **They fail on the base too:** G7's failures are a subset of the base's, so the batch adds no failure. The
       script records `g7-no-new-failure`, the batch publishes, and a fix order goes to the zone that owns the
       failing code (rule 13).
    2. **One passes on the base:** the batch caused that failure through something the trace does not follow, such as
       a data file, a manifest or a constant. The script reruns the checks that pass on the base with one squash taken
       out of the batch at a time (a set taken out whole, §17), and sends back the squash whose removal makes them
       pass, as §8 step 3 sends back a traced squash. The rest lands again and runs G7, as the first bullet says, and
       publishes on that run's record: a pass, or `g7-no-new-failure` when its only failures fail on the base too.
    3. **No one squash's removal makes them pass:** nothing in the batch publishes, since a new break never does, and
       the orchestrator gets the failure with each run's record.

    **A failure that names no place, beside a send-back** (Coord-land #28255). Some failures name no file and no
    missing item, so no zone owns them and no trace can follow them. When no member is traced, they go to the base
    run with the rest, as above. When the same verdict sends a squash back (§8 step 3), they get no base run of their
    own. The rest runs G7 again in full, and any of them that run meets again is routed by that run, as its own
    failures are. Each is filed to orc once, since no file names its owner. It is filed when the rest's landing
    publishes, or with the send-back when nothing is left to land again or nothing publishes. So a failure G7
    recorded is never dropped unfiled, and none is filed twice.

    **A fail that names no failure** (Coord-land #27048, from Kong's severity 1 on g7-fail-base-fixes). Sometimes G7's
    record names no failing check or test: the record holds no failures, or an empty list. Such a fail is refused
    whether or not the verdict traces a failure to a squash (Coord-land #27088). A send-back rests on the failures G7
    recorded, as the base run does, and a failure that G7's record does not hold is not one G7 found. Case 1 must not
    take it either: an empty list is a subset of any base's failures, so it would publish with no proof. The landing
    script refuses it, exit 2, before any send-back, base run or back-out, and moves nothing. The landing waits until
    G7 runs again and records its failures by test, and the verdict is given again. Like the rest of this list, this
    holds on a ccwuji team; jj's path is unchanged and goes with jj (step 7 of moving every team).

    **A comparison rerun that is a tool fault** (Coord-land #47690, Kong; land's rerun-plan-grouped-make 5f8ab370f,
    from creator #47267 and Orc-Dan #47272; ADR 0221). A base or trial rerun of the failing tests can fail before it
    tests anything. It may not parse (`/bin/sh -n` refuses it), it may not start, or it may not run every test ID it
    was asked to run. Such a rerun ran no test, so it is no evidence for either side (§10 step 4, "A run that did not
    finish is no finding"; §28 step 1, missing evidence never counts as a pass).
    - `land-verdict` then exits 5 with one tool-fault line naming the step, the command and why. It moves nothing,
      sends nothing back, files no failure, and records no `g7-no-new-failure`. The landing waits, as for a fail
      that names no failure, and the verdict is given again once the rerun can run.
    - This is G7's slower path under §28 step 1. The tool fault is not treated as a test failure, so no squash
      goes back and no zone is charged. It is only not taken as proof. Every other zone's work goes on. Publishing
      on a comparison that never ran would be the false pass Bob's base-reds ruling exists to prevent.
    - **What proves an ID ran.** A rerun by test ID counts only when a per-test record from the runner shows each
      requested ID ran: a pass line or a failure line naming it, or the runner's structured report (JUnit XML or
      its JSON reporter). Some runners' logs name failures but no per-test passes, such as Swift, vitest, or pytest
      without durations. On those, a requested ID with no line could have passed or never run. So their rerun is
      a tool fault until land asks the runner for its structured report on the rerun (pytest `--junitxml`,
      `swift test --xunit-output`, vitest's junit reporter). That is land's fix-forward, so the wait is not
      permanent.

    **Where these runs happen** (Coord-land #26569). In the integration folder, where G7 ran:
    - **The base run.** Where ccjin's receipts for the base commit answer every failing check, nothing runs and
      nothing is backed out. Only a `proven` receipt answers here (§8 step 3, rule 2). Otherwise the script backs the batch out (`ccwuji back-out`), which leaves integration
      and its folder on the base, and runs there each G7 step that failed. The failures compare by test: a G7 failure
      fails on the base too when the same test fails in the base's run. Only the failing tests need the base, so each
      step runs on the base only the files its failing tests are in, and G4's base check does the same (Orc-Dan
      #41501; ADR 0172).
    - **Case 1.** A batch that was backed out lands again whole, in the same order, and its receipts are committed
      again. Its tree is the one G7 tested, so G7's record stands with no second run, as G1's does on an identical diff
      (§5 step 2). If the tree differs, G7 runs again. The script then records `g7-no-new-failure` for the commit
      `ccwuji publish` would push.
    - **Case 2, the one-out runs.** In landing order, the script lands the batch again less one squash (a set taken
      out whole, §17), reruns the steps that hold the tests that passed on the base, and backs out before the next. It
      stops at the first squash whose removal makes them pass. The rest is then already landed, and G7 runs there in
      full, as the first bullet says.
    - **Case 3.** The batch stays backed out. The script holds each member (`codeteam-land <manifest> land-hold
      <change> --because <the failure>`, §8), so the batch is not landed again until the orchestrator releases it.

    So every publish carries proof that it adds no failure to the base, and nothing waits behind a failure the batch
    did not cause.
- **Taking members off integration** (Orc-Codeteam-jj #26870, from land's m7-set-landing). `ccwuji back-out` takes
  the whole batch off and leaves integration on the base. Wuji has no partial back-out, by design (Wuji SPEC-land 03).
  - **To the base.** §8 step 3 and step 4 already put integration back on origin and land the rest again, so a
    back-out does it. A G8 refused because the base moved backs out onto the base where it now stands.
  - **To before a set** (§17 step 6). When a set member is skipped or marked conflicted at G6 after members before it landed, the
    script backs out, then lands again, in their order, the batch's members that came before the set. Each goes
    through G6 again, as any member does (§8 step 1). No test has run yet, so landing them again costs only their
    merges, and integration's tree is the one it had before the set. The rest of the batch then goes on.
  - **A squash marked conflicted** moves nothing: `ccwuji land` leaves integration where it was before it (Wuji
    SPEC-land 03). So a member that is not in a set needs no back-out of its own.
  - **On request, after a G6 split** (Orc-Codeteam-jj #28155, Coord-land #28157, from Nagatha #28116). Members can
    need each other with no set named to tie them, as they did on ccwuji before sets ran there (§17). G6 may land some
    of them and mark the rest conflicted. Nagatha or the orchestrator then backs the landing out:
    `codeteam-land <manifest> back-out [--hold <change> --because <reason>]...`.
    - Under the landing lock it runs `ccwuji back-out`, which leaves integration on the base. It clears the landing
      record, so every member leaves the landing, as any member that leaves it does.
    - Approvals stand: no squash's commit changed, and G6 checks each one again when it takes it (§8 step 1).
    - Each `--hold` holds that squash as `land-hold` does (§8), with its whole set and its reason recorded, until
      `land-hold <change> --release`. The squashes not held are waiting again, for the next batch or a `land-change`.
    - It is refused, exit 5, with nothing moved or recorded, when no landing is in flight. It is refused the same
      way while the landing's G7 is running (§8, "While G7 is running"), since a back-out then would take the tree
      from under G7's run and its record.
    - Two cases are backed out even while G7 is running, because there G7's record can never publish (house rule 3,
      §28; Orc-Dan #36089 and #36133, Coord-land #36466):
      - **A stale batch.** The landing record's base is no longer where the tool last put the base (§22 step 4), for
        example after a hotfix, so G8 would refuse it.
      - **An untested batch.** G7 has recorded no result IDs after a Jin or Ting refusal (a tool fault, §28 step 1).

      In both, a G7 run still live on the tree is stopped first. Approvals stand here too: no squash's commit changed.
      A squash later moved onto the new base keeps its approval when its `interdiff` is empty (§7 step 4).
- **A conflict only on receipt files** (creator #27493 (3), REQUIRED; jin #27435, tessera #27425). ccjin renames a
  receipt on every run, so two lines of work that ran the same check from one receipt always conflict on it. When a
  join, a squash, a rework or a fold conflicts only on files under `validation/jin/` or `.jin/`, the landing script
  settles it and the step goes on: each such file takes the version on the branch being moved onto,
  or is removed where that branch has none. A conflict in any other file stops the step as before. A receipt is a
  record of a run, not work. A join settled this way counts as moved, so the request's tests run again (§5 step 2).
  G6's landing of a squash is settled the same way by `ccwuji land` itself, from Wuji 0.9.3 (§8 step 1).
  Where ccwuji pauses the step, the script settles through `ccwuji resolve`. A squash, a rework or a fold that
  ccwuji refuses with nothing paused, on a zone still on the old base, is settled by taking origin's version of the
  receipt files into the zone (a commit of receipt files only, under the zone's ZIT lock) and squashing again; the
  step's records are written from that run's answer (Coord-shared #27527, pinned on ccwuji 0.9.1). A zone folder that
  holds uncommitted edits to receipt files is not settled. The folder's refresh refuses, and the step stops there, so
  no edit in the folder is overwritten or lost (shared's dirty-zone-folder-094; Kong via shared #31914). The move after a
  publish replays the zone commit by commit, so a receipts commit at the zone's tip does not reach the commits that
  conflict. On Wuji 0.9.4, a move whose conflicts are receipts only pauses the zone (§9 step 3, "A zone Wuji
  paused"). Its coordinator is told to settle each receipt in the zone folder with `ccwuji resolve`, taking the
  base's version (land 246170ff2, Orc #30679).
- **The switch from mr** (PLAN-finish-wuji step 5) moves no team's history.

**Moving every team from jj to ccwuji** (milestone 7, fact 2bc1afbf; Bob through creator #25933, 2026-12-07: the move
is "for every team at once"; PLAN-finish-wuji-2026-11-27 step 6). The steps follow the switch Designer-Mortar wrote for
codeteam (team-mortar `ledger/reports/M9-jj-to-mr-map.md`, "The switch", answered for Designer-CodeteamJJ #4823).
1. **What comes first.** The move starts once two things hold:
   - A ccwuji release carries the seven verbs, the publish rule and the merge attributes codeteam asked Wuji for on
     12-07 and 12-08 (Orc-Mortar #25935, #25982, #26007 and #26079, the publish rule, and the attributes), which §3,
     §4, §7, §8, §17 and §22 need:
     - a publish rule that takes any one of several evidence names (the evidence rule above; Bob, creator #26146:
       first in Wuji's queue);
     - merge attributes read from `$GIT_DIR/info/attributes` as git reads them, as well as from the committed
       `.gitattributes` (Orc-Codeteam-jj #26258, from Kong's check via shared #26247). Land's install writes the
       `merge=union` rules for the changelogs, `CHANGELOG.md` and `*_CHANGELOG.md`, there (`union_logs.py`,
       `install_union_logs.py`; `DECISIONS.md` and `RULINGS.md` merge as plain text), and jj and git honour them.
       If Wuji reads only the committed file, the first ccwuji landing that touches a changelog
       conflicts. This leaves every team's tree alone;
     - a lead's fixes folded into the request's own commits that last touched those lines, as `jj absorb` does today
       (§4 step 4). PLAN-finish-wuji step 6 has Wuji build it if leads use `jj absorb`, and on 12-07 the session
       transcripts held about 3,300 `jj absorb` commands across 11 teams;
     - a partner's open request as a partner's side (§17 step 3);
     - a zone folder on a merge with its partners for G4 (§17 step 4);
     - a request released from its set (§17 step 8);
     - a widen for one run, and the narrow after it (§3);
     - a hotfix published outside the batch (§22);
     - Kong's fix folded into the squash that is out, with nothing else the zone holds (§7 step 3): `ccwuji squash
       <zone> --fix <request>` (Wuji ADR 0050, Orc-Mortar #26099). §19 step 2, a squash that keeps a held change
       back, gets `--without <request>...` from the same ADR, but §19 is not built yet;
     - a folder over the whole tree, `.`, for orc's zone folder and for an orc cut with no paths, and a zone given
       no path, whose folder holds the root files (step 4; Coord-land #26699, Orc-Mortar #26700). ccwuji 0.8.0
       refuses both: `folder zone` refuses `.`, and `init` refuses an empty path list.
   - The milestone 7 work a team needs to run under ccwuji has published, with `CCWUJI_MIN_VERSION` raised to the
     release that carries those verbs (ccwuji 0.9.0). It does not wait for the rest of milestone 7 (Bob through
     creator #26955, 2026-12-08: "stop inserting work that can be done after the switch"). That work is:
     - shared's seams, land's wave A and zonetool's one-run widen (`ntpnrym`);
     - from land's wave B, the setup's folders (step 4), which `setup_repo` does not make;
     - for a team that runs ccjin (`jin.toml` in its root files), the carry of its receipts into the request's
       commits (`carry_receipts`). Until then, its join is refused under ccwuji.

     The rest of wave B publishes after the move, as its own landings: Kong's fold of his fix, the back-out and
     re-land before a set, and sets under ccwuji (land's wave-b-sets-ccwuji, creator #29627; §17, "On ccwuji"). Until
     sets publish, a ccwuji team that asks for one is refused, with words naming wave B. Each ccwuji path is built
     beside the jj one and changes no team: each team's history is still what its manifest says.
2. **The drain.** Creator opens the move for every team at once. From then on, no team's orchestrator cuts a new
   request, and each team drains to its quiet point:
   - each request folder joined or withdrawn (no Wuji verb takes in a jj folder);
   - no squash out: each published or withdrawn (Kong's approvals name jj change IDs, which Wuji does not know);
   - no landing in flight, and no landing set open;
   - each zone at the base, its joined work squashed and published.
   The landing script's check of a team, a read that creator runs, names each of these that is still open: `codeteam-land
   <manifest> drain-check [--json]` (Coord-land #26564). It prints one line for each open item, naming the request
   folder, the squash, the landing or set, or the zone. It exits 0 when nothing is open and 3 when something is. A zone
   is at the base when its commit is the base's commit. Every publish moves every zone onto the base (§9 step 3), so a
   zone anywhere else still holds unpublished work, or a move that has not run yet. One exception: a zone that
   descends from the base and whose net diff from it touches only check receipts, under `validation/jin/` or `.jin/`,
   holds no work and is not open, since a receipt is a record of a run, not a change to carry across (creator's
   hotfix 356d57ac; Coord-land #27311). A zone with no branch, one never
   cut (orc, on most teams), holds no work and is not open (Coord-land #26628). `ccwuji folder zone` starts such a
   zone at the base's tip (Wuji SPEC-cli 05).
3. **Creator moves each manifest** to `[land] history = "ccwuji"` as soon as that team's check names nothing. The move
   ends when the last team has moved. At the same moment creator does the team's other setup: `ccwuji` installed on
   each machine the team runs on, and the team's settings and generated agent files. History is set in each manifest.
   The code's default does not change (`jj` while the key is absent), because each publish deploys to every team at
   once (product rules): a default changed in code would move every team at that publish, drained or not.
4. **The landing script sets the repository up** on its first command under `ccwuji`, as it sets up jj today, before
   any other step:
   - `ccwuji init` from the manifest:
     - origin, integration and remote;
     - each zone with the paths its zone folder has today, less the root files: its own paths and its deps'. These
       are `zone_folder_paths` less the root files: the zone's owns, its owned tests, its deps' paths, its lane's
       `jin.toml` and the `conftest.py` files above them (Coord-land #26641). The files outside them that its tests
       load are not given to init; G4's run widens the zone folder by them for that run (`ccwuji folder widen`, §3),
       so G4 sees the files a jj zone folder holds (Coord-land #26696). On a ccjin team those files include the
       tracked covers of each check a zone path falls under, as a request folder holds them (§3). Init is not given
       the covers either: it records a zone's paths once, as its folder's lasting cone, and a check's covers change
       whenever a `jin.toml` does (Coord-land #29346):
       - the lane's `jin.toml` is among them on a ccjin team, as a request folder carries it today, when the file exists: a lane with no
         `jin.toml` gives none, since `ccwuji` refuses a path it does not find (Mortar #27196, Coord-land #27296);
       - orc, whose zone folder is the whole tree, is given `.` as it is;
       - "less the root files" takes out only an entry that is a root file or one of its matches;
       - a zone left with no path is given none. Its folder holds the root files Wuji adds to every zone folder
         (Wuji SPEC-cli 05);
     - each root file, a glob given as its matches in the repository, expanded as `missing_root_files` expands it
       (Wuji's cone takes folders, and a path it does not find goes to git as written: Wuji SPEC-folders WO-folders-1);
     - each build-output folder;
     - the evidence rule above.
   - `ccwuji guard install`, with `--chain <folder>` when the repository's git config `codeteam.guardChain` names
     the folder of the repository's own hooks, which then run under Wuji's guard (moot's `.githooks`; creator #28035,
     hotfix slqklsxv). A Wuji without `--chain`, as 0.9.1 is, refuses it, so creator sets the key only where the
     team's Wuji has it. A foreign hook stops the setup, and the hook is named for creator.
   - Then codeteam's own guard comes off: the config hook `install-hook` set on `reference-transaction`
     (`hook.codeteam-land.event` and `hook.codeteam-land.command`) is unset, so Wuji's guard is the one guard on
     integration and origin. Left on, it refuses every move of those refs made without `CODETEAM_LAND_TOOL=1`, and
     `ccwuji land` runs without it (Orc-Mortar #27210, Orc-Codeteam-jj #27213).
   - `/.test-record*` in the repository's `info/exclude`.
   - The folders: each jj zone and integration folder is removed, then `ccwuji folder zone` makes each zone's folder,
     and the integration folder is made as a git worktree on the integration branch. A folder that holds an edit not
     in its commit stops the setup, and the folder is named.
     - **A zone whose ZIT is running** stops it the same way, before any folder is removed (Coord-land #27050). The
       setup takes each zone's ZIT lock without waiting and holds it until that zone's folder is made again. A zone
       whose lock is held is named, and nothing is removed. As in §9, no folder is taken from under a running ZIT.
       The drain (step 2) does not list ZITs, since a ZIT holds no work.

   `.jj` stays: it is the way back.
5. **The words each session works from follow its team's history** until jj is removed (step 7):
   - the role text codeteam renders;
   - the agent files and settings creator generates for the team;
   - the hooks, which read the manifest on every call.

   A session started before its team moved keeps jj's words until its next start. So from the move, the jj wrapper
   still on that session's PATH runs nothing for that team. It refuses and names the ccwuji form: `jj commit` is
   `ccwuji save`, `jj absorb` is `ccwuji absorb`, `jj resolve` is `ccwuji resolve`, and the reads are
   `ccwuji status`, `git diff` and `git log`.
6. **Each team's first landing on ccwuji** runs end to end with its full suite green. If it fails, that team goes
   back:
   - `ccwuji back-out`, if integration moved;
   - the two hook files `ccwuji guard install` wrote are removed, and codeteam's guard is put back
     (`codeteam-land <manifest> install-hook`);
   - creator sets its manifest back;
   - `jj git import` takes in the branches Wuji moved;
   - its jj folders are made again.

   Nothing was rewritten, so its history stands.
7. **One landing removes jj** once every manifest says `ccwuji` and each team's first landing on ccwuji has
   published. It removes every jj path in shared, land, zonetool and the hooks, the jj wrapper, the `JJ` path and
   jj's role text. From then `[land] history` takes only `ccwuji`, and an absent key means `ccwuji`.
   - **Step 4's removal of the jj folders goes too** (Coord-land #28639, from Kong's review of land's jj tail). It is
     a jj path, and every team counted for this step has run step 4 already. A team left out of the count, such as
     a halted one (creator #27844), that runs under ccwuji after this landing still has its jj zone and integration
     folders. Creator removes them when moving that team, before its first ccwuji command, as part of team setup.
     `.jj` itself stays until step 8.
8. **Creator deletes each team's `.jj` folder** once that landing has published. The way back ends there, and
   milestone 7 is done.

## 12. Gates

| Gate | What | Who | Where | Fail |
|---|---|---|---|---|
| G1 | The changed files' ZUTs and the tests the request added or changed, no other ZIT or integration test (§4 step 3); none for a comment-only request (§4 step 5); a set member's on the merge with its partners (§17); only listed generated files, and receipts ccjin made, cross the walls (§18); `tool-check` (`cctao check`) passes, and the join refuses a request without its record (§5 step 1) | request lead | RWT | root cause, fix or return |
| G2 | Change review; none for a comment-only request (§4 step 5) | change reviewer | RWT | lead reworks, 3 tries |
| G3 | Join the zone | request lead | RWT onto zone | back to the coders |
| G4 | ZITs; a set member's on the merge with its partners (§17); again on a squash that keeps a change back (§19) | zone coordinator | ZWT | same lead resumed, in a new RWT |
| G5 | Approval; the first review is the whole review. With approval by the landing tool (§21): a clean merge onto integration and, on a ccjin team, `ccjin proven`, with the model reviews after publish | Kong; the landing tool under §21 | squash, read-only; each fix in its own folder (§7 step 3) | under §21: back to the zone only when it would not merge or ccjin does not prove it, with the files or checks named; every review finding fix-forward after publish. Otherwise: code findings back to the zone (a `roles/` finding is code), or, under `review = "fix-forward"`, approved and each code finding filed forward after publish, an interface flaw as a severity-1 boundary finding with its calling zones warned (§7 step 3); doc and comment findings fixed, misfiled tests moved, by Kong's helpers; a `docs/design/` or `rules/` `.md` finding, which his doc fix refuses, a fix-forward for its owner after publish, nothing back (§7 step 3) |
| G6 | Landing, one batch of approved squashes (§8) | landing script | integration | the conflicted squash back to its zone (a set: every member, §17); the rest go on; a conflict only in `Cargo.toml`, `Cargo.lock` and shared list files never goes back: Kong resolves it at landing, or Nagatha makes his resolution, and under §21 Nagatha makes it (§8 step 1); from Wuji 0.9.3, a conflict only in check receipts never goes back: `ccwuji land` keeps integration's version (§8 step 1); the zone's ZIT lock never holds a landing (§8 step 1) |
| G7 | Integration tests, once per batch; none for a comment-only squash (§8 step 5) | Nagatha | integration | the squash owning the failing code back to its zone (a set: every member, §17), on a ccjin team only when its diff lies in the failing check's cover, after one fresh run of a `flaky` check (§8 step 3); integration back to origin; the rest land through G8 |
| G8 | Publish, once per batch | landing script | origin | integration back to origin; the batch lands again; a member sent back or withdrawn since it landed, or reworked and approved again at its new commit, leaves, with its set (§8 step 4) |
| G9 | Full build, RITs and validation; none on a team whose manifest names `validate`, where quick validation gates `candidate` to `main` instead (§10) | alphaLLM | its clone | fix forward |

A security finding never holds a gate (G1 to G9): it is recorded and fixed forward by a fix order in the owning zone (rule 12; Bob, 2026-11-17, creator #4573). G8 publishes to origin's base branch. In a tool repo that is `develop`, which is public once the Backporter makes the repo public, as it is, with no scrubbing; a leak into it gets a GitHub delete request (Bob, 2026-11-19, creator #6024 and #6034). The Backporter's move from `candidate` to `main` refuses a change that still carries an open security finding, and it is the only step that does: G8's move of `develop`, public or not, and any push of `develop` are never held for one (Bob, 2026-11-20, Q-develop-publish-gate (a), creator #7283: "main is stable and secure; develop is fast-moving develop with no promises and no social contract"; catalog rule 12).

**The publisher's step is code** (Bob, 2026-12-10, via creator #30157, decision 5 of the Dan charter gap list: "it needs a develop as do all teams; develop, main, candidate and request-worktrees"). On a team with the three branches of §25 step 2 (every team `init` sets up; codeteam-jj and our other running teams once creator switches them), G8 publishes `develop` and pushes it ("Integrate pushes to develop", Bob, 2026-12-11), G9 (`validate-run`) tests `develop`'s tip, and two commands the publisher (the team's Backporter) runs move the other two: `codeteam promote` moves `candidate`, and `codeteam publish` moves `main` (`ccdan promote` and `ccdan publish` once the program is renamed; Bob, 2026-12-11, creator #31212). They replace the single `release` this section named before, which was never built. A tool repo whose Backporter scrubs what goes onto `main` does it on `candidate`, between the two commands.
1. **`codeteam promote <manifest> <commit>`: develop to candidate.** `<commit>` is a `develop` commit whose G9 run passed: the charter's "the full build and the tests between zones then run once, and the publisher moves that commit to `main`". Any other is refused, naming the run it lacks. A hotfix is the one exception (step 6). On a team whose manifest names `validate` there is no G9 run (§10): `<commit>` is any `develop` commit, which Jin proved before G8 published it, and quick validation gates the move to `main` instead. It moves `candidate` to `<commit>`, fast-forward only, and pushes it to the team's remote. A `<commit>` that `candidate` is not an ancestor of is refused. A `<commit>` that `candidate` already holds moves and pushes nothing, so no release workflow runs again, and `promote` says so. It holds no security refusal: no move of `develop`'s work short of `main` is held for a finding (rule 12).
2. **`codeteam publish <manifest>`: candidate to main. The refusals.** It refuses, and moves nothing, while any of these is open on a change in `main..candidate` (a squash G8 published, a hotfix (§22) or the landing tool's own cut, matched by its commit, its change ID or its work orders):
   - a security finding, of any severity (rule 12);
   - a severity-1 finding of any kind;
   - a validation failure (a finding filed by validation).

   The second and third are Bob's Backporter rule (branch standard, 2026-12-22): what goes to `main` must be as stable as `main` or more, and must carry no in-flight bug that breaks it (land's `publish_refusals`, 14349d93e; ADR 0171). It names each one (id, severity or test, file:line, owning zone). When the work orders of a published change in the range cannot be read, it refuses too, naming the command that fills them (`backfill-wos`), since a finding filed on them cannot be checked. A finding fixed forward is closed by the fix's publish onto `develop`, so a later promote and publish that carry the fix go through. Moving `main` to a new line, the one exception Bob's rule names, is written with the line switch.
3. **The move.** Otherwise `publish` moves `main` to `candidate`, fast-forward only, and pushes it to the team's remote. A `candidate` that `main` is not an ancestor of is refused. The repository's guard refuses any other move of `main` or `candidate` (creator sets it up at the switch; `init` sets it up on a new team). Neither command holds a gate from G1 to G9 or waits for a landing. The command prints `Published` for a promote outcome of `promoted` or `pushed`. For any other successful promote outcome it prints `Held`, the short commit, outcome, branch, target and pushed state, followed by the promote answer's lines, and exits 1.
4. **The live checkout follows `main`** on such a team, not the base. §9 steps 8 and 9 (the checkout's move, the restarts and the rapid reload) run at each `publish`, on the commit `main` moved to, and not at G8. So what every team runs has passed G9, or quick validation on a team whose manifest names `validate` (§10), and carries no open security finding: the charter's `main`, "the branch other people use", and its always-true 6.
5. **When they run.** After each G9 pass on `develop`, the landing tool sends the publisher one REQUEST naming the commit, as §22 step 7 does for a hotfix, and does not wait for the promote or the publish. On a team whose manifest names `validate` there is no G9 pass and no such REQUEST: the publisher promotes by hand, since automatic promotion is Dan 2.x's (§10).
6. **A hotfix** (§22) publishes onto `develop` as on any team, and the tool sends the publisher its REQUEST (§22 step 7). The publisher runs `codeteam promote <manifest> <hotfix commit> --hotfix`: in place of a G9 pass it takes the hotfix's own checks (§22 step 3, its `hotfix-tested` record). Then `codeteam publish`, whose security refusal stands, without waiting for quick validation (§10). Since `candidate` and `main` move only forward, they also carry the work published before the hotfix, which G7 has tested.
7. **A team without the three branches** (a running team creator has not switched): `promote` and `publish` refuse, naming the branch that is missing, and G8 publishes the base as before.
8. **The release** (Bob, 2026-12-11, creator #31921: "If we want a manual gate in the future that would be on main
   and the Backporter could ask us if the release is approved. Candidate would just auto build the tools and that's
   the one we install and test; if it works, approved just makes main repeat what candidate already did."). This
   step is for a repository that ships builds, such as a tool repository.
   - **No manual gate in any GitHub environment, ever.** No environment that Dan, creator or a workflow sets up has a
     required reviewer or a wait timer. The release workflows run with no person in them.
   - **The candidate builds the release.** Each push of `candidate` (step 1) runs the repository's release workflow
     on the candidate commit. It builds the full signed release:
     - every platform the tool ships;
     - checksums;
     - minisign signatures;
     - build provenance.

     It publishes these as a GitHub pre-release, tagged with the version on the candidate commit. That pre-release is
     what our machines install and test.
   - **Whose the workflow is** (creator #32425). The release workflow lives in each repository that ships builds, and
     it is the Backporter's, as the repository's GitHub settings and workflows are. The pattern is mootx01-ce's
     `candidate.yml` and `release.yml`. Dan writes no workflow and only pushes branches. It pushes with the
     repository's existing git remote auth and needs no new credential. The build's signing keys are repository
     secrets, which the Backporters set.
   - **The version** (Bob, 2026-12-11, global rule 17, creator #32242). The version on the candidate commit follows
     rule 17:
     - A tool still building its spec releases `0.x.y`.
     - A tool whose spec is built, and that now works on found work, releases `1.0.0`.
     - After that, a release with a new feature moves the second number and sets the third to 0 (`1.1.0`). A release
       with only bug fixes moves the third (`1.1.1`). The first number stays 1.
     - Dan itself keeps its `0.x` numbers until the Dan charter gap list (creator #30157) is built. That release is
       `1.0.0`.
     - While a tool is at `0.x`, the numbers move the same way: a feature moves the second number and sets the third
       to 0 (`0.2.0`), and only fixes move the third (`0.1.1`). The first number stays 0 until `1.0.0`.
     - A tool with no release under this scheme yet starts at `0.1.0`. Its tag is `v<version>`, as `v0.1.0`, and
       replaces any date tag (`v<YYYY.MM.DD>`) it used before (Backporter #32247). So Dan's first CE release under
       rule 17 is `v0.1.0`, and each later CE cut moves the second number when it carries a feature and the third when
       it carries only fixes.

     The number follows what `<commit>` carries past the base's commit (below: `main`, or `candidate` when its
     pre-release is the base): any new feature moves the second number, and only fixes move the third. The orc zone
     writes it into the package file in a normal request on `develop` before the promote (creator #35335; ADR 0159):
     the publisher cannot commit to `develop`, and `promote` only checks the number.
     - **Where the version is read** (creator #32425). The version is the one in the repository's own package file
       at `<commit>`: the root `Cargo.toml` (`[workspace.package]` or `[package]` `version`), `package.json`,
       `pyproject.toml` or the Swift version file, whichever the repository has.
     - **The last release** is the highest `v<version>` tag reachable from `main`. The GitHub releases mirror the
       tags.
     - **The base** (land #35461; ADR 0162) is the higher of the last release and the version of the unpublished
       pre-release on `candidate`, when there is one. That pre-release's tag is already built, so the numbers count
       on from it.

     `codeteam promote` refuses a `<commit>` (step 1: the `develop` commit it is asked to move `candidate` to) whose
     version is not one of the next numbers after the base. It names the base and the numbers it allows, and names
     the pre-release's tag when the pre-release is the base. So with `v1.2.0` released and `v1.2.1` unpublished on
     `candidate`, it allows `1.2.2` and `1.3.0`, and refuses `1.2.1` itself, so no tag is built twice (§14 item 4).
     `codeteam publish` names the version it makes the release.
   - **The gate, when a team wants one: `[land] release_gate`.** Creator sets it, as team setup.
     - `"none"` is the default. The publisher runs `codeteam publish` once the candidate's pre-release has built and
       tested clean, and asks no one.
     - **"Tested clean"** means three things. G9 passed on the commit, which `promote` requires (step 1); on a team
       whose manifest names `validate`, the orchestrator's quick validation of `candidate` passed instead (§10). The
       release build passed, which `publish` checks (below). And the publisher's own install test of the
       pre-release passed on our machines, which it runs before `publish`. No other record is kept or checked.
     - With `"ask"`, the Backporter first asks Bob in chat: `release <tool> <version> approved?`. `publish` runs only
       on his yes.

     There is no other manual gate.
   - **Publish repeats what candidate did.** `codeteam publish` (steps 2 and 3) also refuses while the candidate
     commit's release build has not passed, and names the run. Otherwise it moves `main` to the candidate commit and
     makes that same pre-release the release, by clearing its pre-release mark. The binaries, checksums and
     signatures are the same ones, and nothing is built a second time.
   - **In pull-request mode** (ADR 0136), the pull request's merge is the publish, and the same pre-release becomes
     the release when it merges.

A hotfix (§22) goes through none of G1 to G7. Only its own compile and the tests of the files it changes run, then G8
publishes it alone, and it is reviewed after it publishes, every finding fix-forward.

## 13. What jj removes from our code

| Ours today | jj |
|---|---|
| `wo-cut` and the worktree setup | `jj workspace add`, sparse |
| Merging integration into a worktree before landing | `jj rebase` at G3 |
| Half-merged folders after a conflict | Conflicts recorded in the commit |
| Checks for uncommitted changes | Every edit is saved as a commit |
| Tracking work by branch and tip hash | One change ID per squash |
| Hand clean-up after a bad command | `jj op log`, `jj undo`, `jj op restore` |
| `alpha-bisect` | `jj bisect run` |
| Store clean-up | `jj op abandon`, then `jj util gc` |

## 14. To settle before it is built

1. **The guard.** Settled (Bob, 2026-11-11). The landing script is the only thing that moves integration or origin. Before each landing it checks both are where it last put them; anything else stops landings and goes to the orchestrator. The git hook stays for plain git.
2. **Git attributes.** jj ignores them. codeteam's `DECISIONS.md`, `CHANGELOG.md` and `*_CHANGELOG.md` files, and moot's `CHANGELOG.md` files, merge without conflict only because of `merge=union` rules; codeteam's are in `.git/info/attributes`, not `.gitattributes`. Settled (Bob, 2026-11-11): the landing script and the Stage 6 move run a jj merge tool `union` (`git merge-file -p --union`) on each conflicted path that `git check-attr merge` reports as `union`, and only those; any other conflict goes back to the zone. Still open: moot's audio and video use LFS, and its scripts use `eol=lf`.
3. **The code index in a folder: Ting** (Bob's throughput pass, creator #32170; Orc-Ting #32163, Ting's spec rule
   11; ADR 0145). CodeGraph is gone from every team (Bob, 2026-12-10), and Code Chi Ting is the code index. A ZWT or
   RWT with no `.ccting/ccting.db` gets the team checkout's whole Ting index, by an SQLite backup copy, in about
   0.1 s, against 5 to 10 minutes for a `ccting init`. It runs `ccting init` only when the team checkout has no
   index; a failed copy from an indexed checkout leaves the folder unseeded and starts no init (land's
   seed-folder-ting). The copy covers paths outside the folder's sparse set, and that is allowed: a wider index
   answers no worse in a sparse folder. Before a folder goes, `forget_folder` unregisters it only when it has its
   own index and its own registered project root. A covering registration belonging to another root is reported and
   left in place; it does not run `ccting uninit`. The CodeGraph rules below are
   history; their "stops happening once Tessera lands" does not apply to Ting.

   Earlier, the **CodeGraph server spec** (`team-codegraph/SPEC-codegraph-server-2026-10-30.md`):
   - rule 3: an index always covers the whole repo of its worktree. v5.5 departs from it for zone folders, whose indexes cover the zone's sparse paths only; integration's folder is full, so its index follows rule 3;
   - rule 7: the hook sends a folder's queries to its own git root, so an RWT queries its own index, never its ZWT's;
   - rule 11: an RWT's first query copies in an index from a sibling (the nearest complete one, which may be the full integration index), and that copy is kept. That copy is a sibling's whole index, so it may cover paths outside the RWT's sparse set; that is allowed while CodeGraph is the code index, as our CodeGraph server build needs, and stops happening once Tessera lands (Bob, 2026-11-19, Q-rwt-seed-scope). The index is unregistered and deleted when the folder goes (Bob, 2026-11-19, creator #4873: each tree keeps its own seeded index; creator #5970: lazy seeding works).
4. **A version promoted twice** (§12 steps 1 and 8; Orc-Dan #32454; settled by creator #35335, ADR 0159). A later
   `develop` commit promoted with the same unreleased version as the pre-release already on `candidate` would reuse
   that pre-release's tag. `promote` refuses it and names the pre-release's tag, so no tag is built twice; the orc
   zone moves the version first, counting on from that pre-release (§12 step 8, the base; land #35461, ADR 0162).
   Promoting the commit `candidate` already holds is settled in step 1: nothing moves.
5. **Not tested:** making several folders at the same moment (jj bug, closed 16 October; fix in 0.47.1 not confirmed); moving a ZWT whose files have changed since its last jj command; Watchman on moot's size.
6. jj 0.47.1 is installed; team mortar runs this flow live.

## 15. Decisions and plans live in MOOT

Bob, 2026-11-16 (creator #3927): "the biggest flaw in codeteam is that the agents LOVE MD files for decisions and plans. We use MOOT, not MD files. Because of the MD files they keep losing track of what they are supposed to be doing, go in the wrong direction, and undo previous decisions by building something non-standard. CodeTeam-JJ needs to close that gap."

1. A fact is memory: what happened and why, filed with moot_file_fact on the subject it concerns (a stage, a gate, a tool, a lane's walls, a test rule). A newer fact on the same subject retires the old one (moot_retire_fact). A fact is labelled as Bob's only when it came from his "make this a rule" and quotes him (Bob, 2026-11-24, STEP1-creator-2026-11-24 A.2).
2. Plans are MOOT memories: an order's plan is filed at zones/<zone>/orders/<order>, linked to the decisions it relies on; handoffs go to moot_write_journal.
3. Search the facts before acting: the coordinator before it writes an order, the lead before it plans, and Kong at review run moot_fact_search on the subjects the work touches.
4. Nothing is failed, held or sent back for contradicting a fact (Bob, 2026-11-24, STEP1-creator-2026-11-24 A.2).
5. A weekly moot_hunt_contradictions over the decision facts, which the designer reviews.
6. No new MD files for decisions, plans, handoffs or working notes. settled.md, docs/RULINGS.md and the ledger reports are imported once as facts and memories, then kept read-only as history. The specs, README and the docs people read stay in the repo.
   Amended by creator #3939 item 2: the ledger reports are not imported; they stay on disk as history.
   Amended by creator #35621 item 3 (Bob, 2026-12-17; ADR 0166): a team without the memory plugin (§24 step 1,
   "Detecting the memory plugin") has no MOOT to hold its facts, so `codeteam decide` and `codeteam milestone` append
   one fixed-format row each (date, kind, team, subject, text) to the team folder's `ledger/decisions.md`, and
   `codeteam decide --list <subject>` reads them back. Only those verbs write that file, and it is that team's one
   decision store. A team with the memory plugin keeps its decisions in MOOT and never writes the file; when MOOT is
   down there, step 7 applies.
7. Moot down: work that needs no decision goes on; work that touches a decided subject waits for the fact check, and Kong records the check as not run.

Sources: conversation with Bob, 2026-11-10; jj command reference and config documentation, release 0.47.1 (sections on workspace, sparse, squash, restore, rebase, run, bisect run, fix, absorb, interdiff, util gc, snapshot settings); moot's `.gitattributes`; measured disk use of `team-moot`.

## 16. The plan is the designer's; found work is the orchestrator's

Bob, 2026-11-18 (creator #5328; catalog 4731620): designers were drifting into found work and losing the plan.

1. The designer owns the plan: an ordered list of milestones set with Bob, each with a goal and a done condition the records can check. They are MOOT facts (§15): one per milestone, subject `milestone <team> <n>`, and one `current milestone <team>` naming the one in hand.
   - **The milestone status fact has one form** (Orc-Dan #47417, creator #47427, runtime #47388; ADR 0216). The
     orchestrator keeps the team's progress in one fact, and `codeteam milestone` writes it: subject `<product>`,
     predicate `milestone status <product>`. The writer files the new fact, reads it back, and then retires the one
     it replaces. So one is active at a time. Before filing, the writer searches MOOT with both the subject and
     `milestone status <product>` predicate; a decision filing's initial search has no predicate filter.
     - Every reader, the Director included, reads it by that subject and predicate, through the milestone reader in
       the writer's own store. It never reads it through the decisions reader, which takes only `decided` and
       `decision needed`, so decisions and milestones are never mixed.
     - A search that comes back incomplete is a tool fault (§28), never read as "no status". So is a retirement that
       failed, unless its read-back settles it (the next bullet).
     - **What makes a MOOT read incomplete** (creator #54741; ADR 0268). MOOT labels every reply's envelope
       `meta.completeness: incomplete`, writes included, so Dan never reads that field. A reply is read by its data.
       A search is incomplete when it returns a full page, as many facts as the reader's limit (100). A read has
       failed when it has no reply (a transport failure or JSON that does not parse), when its `meta` or `data` is
       null, or when its data holds no facts list.
     - A fact filed by hand under another subject, such as `milestone status <team>` as the subject, is not read.
       It is left as it is: no live fact is retired to fix this.
     - Dan 2.x shares this form, through creator.
   - **A retire that fails is settled by reading it back** (runtime's decide-file-before-retire, 78e1e8ef1 and
     1c82774aa; FIX-FORWARD qwokonzp#154, Orc-Dan #49847; ADR 0236). This holds for `codeteam decide` and
     `codeteam milestone`, which share one store. The new fact is already filed and read back active before any
     retire. When a retire call fails or times out, the writer reads that subject and predicate's timeline back
     (`moot_fact_timeline`):
     - **Settled.** The read has not failed (the bullet above) and shows the old fact `withdrawn` or `retired`. The retire is done: the
       command exits 0 and writes one stderr line, `<program>: filed; older entry retired per read-back: <the
       call's failure>`.
     - **Still active.** The old fact reads `active`. The command exits 1 with `<program>: filed, but older entries
       were not retired: <the call's failure>; fact <id> is still active`. After a timeout, the line adds that the
       outcome is unknown.
     - **Unknown.** The read fails, the fact is not in it, or it shows any other state. The command
       exits 1 with the same `filed, but older entries were not retired` line, which names the outcome as unknown
       and the read-back's reason.
     - The writer stops at the first retire it cannot settle, and later old facts are left for the next run.
     - A filing that MOOT did not confirm exits 1 with `<program>: moot did not confirm the <noun> was filed:
       <reason>`, and retires nothing.
     - Before this, every failed retire exited non-zero, even when MOOT had done it. A settled retire is a fact read
       back complete, not missing evidence, so it is no tool fault (§28 step 1).
2. On every wake the designer reads the current milestone, checks it against the landing records (its work orders landed, open, bounced; `codeteam-land <m> queue`; `findings --open`) and chases what blocks it. It reports to Bob on the milestone only: done, in progress, blocked on whom, and the decisions it needs.
3. Only Bob changes the plan: the current milestone, its done condition or the order. A new idea goes to a `next review <team>` fact, brought to Bob when the milestone is done or when he asks.
4. The designer starts no work order or brief outside the current milestone.
5. The orchestrator owns found work: findings, fix-forwards, test moves, cleanups and small bugs. It handles them from the record, in lanes the milestone is not using, with milestone work orders always first. Only a truly new need goes to the designer, as one line; one that does not block the milestone waits on the `next review` list.
6. Designers, orchestrators and zone coordinators keep Claude Code's task list (TaskCreate, TaskUpdate, TaskList, TaskGet) as a working checklist that survives compaction (creator #5344; catalog e7b9c25). It is never the record: milestones stay MOOT facts and work orders the landing records, and those win on any disagreement.

## 17. Sets: changes that compile only together

Bob, 2026-11-22 (#8726 (c), Q-v55-cross-zone-change): "The v5.5 spec gains a way to land a set: G1 and G4 run on a squash merged with its named partners, and the set batches together." It is for a change that compiles only together with another zone's change, as when Tessera's Kit pin (root `Cargo.toml`) needed store's three lines and store's lines needed the pin. Each zone keeps its own walls: no squash carries another zone's files, except the generated files §18 lists.

**On ccwuji** (creator #29627, REQUIRED, from Orc-Aimodel #29619; Orc-Codeteam-jj #29629 and #29630; land's wave-b-sets-ccwuji). The steps below were written for jj. On a team whose history is `ccwuji`, they run under the same rules on the `--with` flag that Wuji gives `folder request`, `join`, `folder refresh` and `would-merge`, and on `folder release` (Wuji ADR 0047; ccwuji has no verb of its own for sets, Coord-land #29641). Where a step names a jj command, the call here takes its place:
- **Step 2, the cut.** `codeteam-land <manifest> wo-cut ... --with <zone>/<request>` runs `ccwuji folder request <zone> <request> <path> --paths <p>... --with <partner>...`. The folder is made on a merge of the zone's tip with each partner's side, and Wuji records the partners. A partner named by its request is that request's saved work while it is open, else its zone's tip (Wuji SPEC-join WO-join-6): step 3's partner side. A merge that conflicts is refused, exit 3, and nothing is made.
- **Step 3, the join.** `ccwuji join --with <partner>...`. A partner recorded as `ZONE@REV` keeps that cut-time pin in the request record as evidence, but the join strips it: its ZIT lock, partner-side zone ref and `--with` argument use the bare zone. A partner that has moved follows the ordinary rebase and retest path; the cut-time pin does not hold it at the join. With the zone and the partners unmoved, the zone takes only the request's own commits. When one has moved, the request is replayed onto a new merge, and G1 runs again there before the next join, as step 3 says. A partner that conflicts is refused, exit 3, with nothing moved. The join keeps step 3's lock order ("Locks"). Wuji's join moves only the request's branch and folder and the zone, never a partner's commits, so the bullets on a commit a rewrite has hidden and on other folders on the request's commits are jj's.
- **Step 4, G4.** `ccwuji folder refresh <zone folder> --with <partner zone>...` puts the zone folder on a merge of its zone's tip with each partner zone's tip, with their paths, for the run, and a plain refresh brings it back after it. A widen made for the run is narrowed after it, as for any G4 run (§11 step 4). The zone branch never takes partner content.
- **Step 5, the squash.** Each member makes its own squash, as before. G5's check that it would merge onto integration with its partners' squashes is `ccwuji would-merge <squash> --with <partner squash>...`, which merges each in the order given and names the first step that conflicts.
- **Step 6** is the landing's and does not change: the set landed whole in its order, held whole, and backed out whole (§8; §11, "To before a set").
- **Step 8, a member's open request when the set ends or drops it.** `ccwuji folder release <request folder>` saves the folder's unsaved work, then puts the request on its zone with no partners. A release that conflicts is refused, exit 3, and the request keeps its partners, so its join takes only its own commits onto the zone: step 8's "A request that cannot come off". A release that fails for any other reason keeps the set: `codeteam-land set --end` exits 5 naming each folder still held, and running it again ends the set once they are released. Ending the set anyway would lose which folders are still held, as Moot's half-ended set did (land c506e4a0d; Orc-Dan #38197 and #38436; ADR 0170).
- **Partners kept across a resolve** (Bob, 2026-12-23, via creator #47018: "Wuji retaining partners across resolve:
  unchanged inputs join without repeating conflicts, changed partners remerge"). After `ccwuji resolve` settles a
  partner conflict, the request keeps its partners. Its next join, with the partners' inputs unchanged, takes the
  resolution and does not meet the same conflict again. A partner that has changed since is merged afresh. This is
  Wuji's to build. Until the installed ccwuji does it, Dan's regression row for the repeated conflict stays open as a
  visible expected failure, and it closes once that row passes against Wuji.
- A piece that needs a Wuji verb the installed ccwuji lacks keeps refusing, naming the gap, as before.
- **The floor.** These `--with` flags, and the `WUJI_FOLDERS_WAIT_SECS` setting the landing script uses to be refused at once on a held folders lock, need ccwuji 0.9.3. So shared raised `CCWUJI_MIN_VERSION` to 0.9.3 (shared rpmkxzqk; Kong #29666, Orc-Codeteam-jj #29667). The floor is now 0.9.4: the paused zone (§9 step 3, "A zone Wuji paused") needs 0.9.4's zone pause, and `ccwuji resolve --actor` in a zone folder. 0.9.3 is refused (shared's ccwuji-floor-094, #31233; Kong via shared #31485). §11 step 1's 0.9.0 stays as it is: it was the switch's condition.

1. **Naming a set.** The orchestrator names a set when it cuts the orders, or when a zone finds that its change compiles only with another zone's change: the zones (its members), the order in each, and the order the squashes land in. The landing records hold it. Each member's other members are its partners.
   - **Only a compile dependency** (Bob, 2026-12-25, via creator #52217 and #52266: "each zone stands alone ... No
     administrative partner waits ... Genuine compile dependencies are priority one"; ADR 0257 amendment 2). A set
     names a partner only when the member's change does not compile, or does not pass its tests, without that
     partner's change. No set is named to group work, order landings or keep zones together for any other reason,
     and no zone waits on another zone for any other reason. An open set's dependency is the team's first priority:
     the partners' requests are worked before other work in those zones.
   - **One open set per zone** (creator #48965, from Jin #48959; Orc-Dan #48970; ADR 0230). A zone is a member of
     at most one open set. Naming a set with a zone that another open set holds is refused, exit 2, naming that set:
     `set <name>: <zone> already in set <other>; end it first`. A zone's partners, the merge its G4 runs on and the
     set its squash lands with are each read from that one set, so a zone in two sets would have no single answer
     to any of them.
   - **The next set waits for its predecessor's end.** The tool keeps no queue of sets. The orchestrator keeps the
     order of its next sets and names each one once the set holding its zones ends (step 8). Nothing proven before
     that carries over: the publish moves every zone onto the new base (§9), a member's join runs G1 on the merge
     with its partners' sides (step 3), and G4 runs again whenever a partner zone's tree changes (step 4). A member
     zone's work outside the set squashes and lands alone meanwhile (step 5, §19).
2. **Stage 1.** While the set is open, the RWT of a request the set names is made on a merge of its zone with each partner zone's newest commit (`jj workspace add <folder> -r <zone> -r <partner> …`), so the lead codes and runs G1 against the partners' changes. A member zone's other requests are cut on their zone alone, as outside a set (creator #35335; ADR 0159). A partner merge comes only from a named set: `wo-cut --with` for a request no set names is refused before anything is made, and the refusal names both ways on: name a set, since the changes compile only together, or cut without `--with` and wait for the partner to publish (§19) (Orc-Dan #41397, land #41404; ADR 0171). A partner merge at G1 with a partner-less zone at G4 would test two different trees. Each of the lead's commits holds only its own change: jj keeps a commit's own diff against its parents, never theirs. Once a join has put the folder on a new merge (step 3), that merge's partner sides are the ones step 3 reads.
3. **Stage 2.** The join drops the partners: `jj rebase -s <first request commit> -o <zone>` (not `-b`, which would carry a partner's commits onto the zone). The zone does not move yet: G1 runs again on a merge of the rebased request's last commit with each partner's side, and only when it passes does the zone move to the request's last commit, as §5 steps 2-3 do for any request.
   - **A partner's side** is the committed work of the partner's open request folder in the set, when there is one: the folder's last commit, read without snapshotting the folder. Otherwise it is the partner zone's newest commit. Bob, 2026-11-30 (creator #21754 (2)): "a member's G1 check after the join runs on all members' joined work, or the tool lets the second member join first, so a set whose members only compile together can pass". In HTao's set, engines' G1 on the merge failed on five literals that sat in cli's unjoined folder.
     - **A partner that has joined** (Coord-land #41937; ADR 0171). Once a member's request has joined, the set needs only its joined work: the commit on its zone that holds that join. Anything newer on that zone is unnamed work, which lands alone (steps 2 and 5), so it is not the side. G4 and G5 still run on the partners' newest commits (steps 4 and 5).
       - **The join commit is the side even when the request ref is gone** (vmnkkuot#77; ADR 0272). A joined partner whose request ref is no longer on its zone, and which has no kept tip, still has a side: the commit on its zone that holds its join, a landed partner's too. The zone's newest commit never stands in for it, since anything newer is unnamed work. When no join commit can be read, the join refuses, exit 5, naming the partner, since missing evidence never carries (§28 step 1).
     - **A dropped tip** (the tip `folder-remove --drop` keeps under `refs/wuji/dropped`) that the zone does not contain is work that never joined. It is never a side: the zone's newest commit is.
   - **What this allows.** Reading the partner's folder lets a member join before a partner whose unjoined work it needs, which is the second branch of that rule. The partner's own join then runs G1 against this member's zone, which holds the member's work by then.
   - **A partner fix made on its exit-3 merge.** A partner commit made on a merge with this request's own commits is left out of the partner's side, because it would bring the request's own commits back into the merge. Such a fix reaches this member's merge once the partner joins again, and that join's G1 runs against this member's zone.
   - **Read once per join.** The sides are read once per join, so the merge G1 is judged on and the folder's next merge name the same partner commits, even if a partner folder or zone moves meanwhile.
   - **A commit a rewrite has hidden** (Orc-Codeteam-jj #24950 (a), from mortar op e18049f7). Just before the join rebases the request, moves the zone's bookmark or makes the folder's next merge, it reads again each commit it read earlier for that step: the request's first and last commits and each partner's side. When a jj rewrite has hidden one since, such as a zone's move after a publish, the join refuses, exit 1, naming the change, the commit it read and its current commit. It has then rebased nothing, moved no bookmark, made no merge and saved no record; the next join reads the commits afresh. Given a hidden commit, `jj new` revives it and its change goes divergent: on mortar at 12:00 on 12-03, a set join's `jj new` revived `f1fb8147`, the squash of mortar's zone land, which the move had just rewritten.
   - **Other folders on the request's commits** (Coord-land #25855, from mortar's divergent change, Orc-Codeteam-jj #25700 and #25856). The rebase moves every descendant of the request's first commit. So a folder whose working copy sits on the request's commits moves with it, under its agent, such as a partner's folder on its exit-3 merge. Before the rebase, the join reads each such folder's working copy, which saves an unsaved edit into it, so the rebase carries the edit. After the rebase, it updates the folder (`jj workspace update-stale`), as §9 step 5 has the landing script do for any folder it moved. A folder the join cannot read or update is named on a line of its own. An edit made in that folder between the read and the update can still fork its working copy: the join takes no lock that sessions take.
   - **Locks.** The join holds the ZIT lock of each zone it rewrites under for the whole join, waiting for each: its own zone, each member zone of its set and each partner its record names. It takes them in zone-name order. So it waits for a partner zone's running ZITs, as any join waits for its own zone's (§6 step 2), and two partners' joins never wait on each other in a circle.
     - **No wait on Wuji under those locks.** While it holds them, the join calls `ccwuji join` without waiting. When Wuji answers that its own lock is held, the join does not sleep and retry under the ZIT locks. It releases every ZIT lock it holds, waits, and starts the join again from the first lock. A request is joined, and its folder reset, only within one try that holds all its ZIT locks, so §6's guarantees stand. The waits are bounded: a join still busy after the team's deadline reports a tool fault (§28 step 3), with what holds the Wuji lock.
     - **Until Wuji can answer at once.** ccwuji 1.3.0 waits on its join lock with no bound and does not honour `WUJI_FOLDERS_WAIT_SECS=0` there (Coord-shared #43016). Until it answers busy at once, joins run one lane at a time, so that no two joins wait on each other's locks.
   - **A set changed mid-join.** When the set is named again, ended or renamed after the join chose its zones, the join exits 3 before it rewrites anything, and the next join reads the set afresh.
   - **A pass stands** when the partner commits that moved since it ran touch nothing in the member's reach (its zone's scope directories), as step 4's same-tree rule does for G4; a partner's join alone does not rerun it (creator #20142, on Orc-Moot #18465).
     - **The same rule for tool-check** (Coord-land #47525, Kong; land's set-merge-follows-partners, c8e39d529; ADR
       0217). A partner's side may move forward past the tip ccwuji recorded at the merge. Tool-check counts the
       folder as still on its partner merge only when no commit in that move touches the member's reach. Then its
       pass carries into the join, as a G1 pass does.
       - When a moved commit touches the member's reach, the folder is off its merge. Tool-check refuses with the
         off-merge line, naming the partner zone, the request and `codeteam-land <manifest> join <request>`, which
         puts the folder on its current merge (ADR 0217 amendment 1; `ccwuji folder refresh` is for zone folders
         only, and Wuji refuses it for a request).
         So the Tao check is judged on the partner content that the member's files meet.
       - A partner side that moved back or was rewritten, or one with no recorded tip, stays refused, as land built
         it.
       - The join applies the same test through `pass_stands`. So a pass that tool-check carries is one the join
         would take.
   - Joining takes the zone's own changes only.
4. **Stage 3, G4.** This step is for a member zone whose joined work carries a work order the set names. One whose joined work carries none runs §6 step 2's plain G4, and its squash lands alone (step 5; ADR 0185). The ZITs run with the ZWT on a merge of the zone with each partner zone's newest commit (`jj new <zone> <partner> …`), with the partners' paths added to the sparse checkout for the run. The ZWT then goes back to the zone (`jj new <zone>`). The commits are read once and read again just before the merge is made; one a rewrite has hidden meanwhile refuses the run, exit 1, before any merge or test, as at the join (step 3). The pass is recorded against the partner commits it ran with and their trees; if a partner zone's tree changes before the squash is made, G4 runs again, as Stage 3 step 5 does after a new origin. A partner whose newest commit is new but whose tree is the same, as after its own squash, counts as unmoved (Bob, 2026-11-22, on Orc #10029): the same content gives the same result, so a rerun proves nothing new.
   - **A partner whose set work has not joined** (Coord-land #47109; ADR 0213). The merge holds each partner zone's
     newest commit, so it holds a partner's set work only once that work has joined. Before then, a set whose members
     compile only together cannot pass, and a run would only spend the check slot. So `zit` exits 5 before anything
     runs, naming each partner request the set names whose work its zone does not yet hold. The zone runs `zit` again
     once those partners have joined.
     - The zone's other joined work does not wait for this. The coordinator holds the set member's change back
       (§19) and runs the plain G4 on the rest, which then squashes and lands alone.
   - **A set it cannot run whole** (Coord-land #47594, land's recut-keeps-set 1779176b7, from creator's wave3-c
     case; Orc-Dan #46827 and #46876; ADR 0218). `zit` refuses before the lock, any merge or any test, exit 5,
     with one stderr line naming the set, the zone and what is missing, in these cases:
     - **A stale name.** The set names a request of this zone that is no longer open: retired, dropped or
       replaced. Meanwhile the zone holds request commits the set does not name. The set then names work the zone
       will never hold, so the coordinator names the set again with its current requests (`set`), exact names
       only, never by suffix. At wave3-c the set still named `WO-cli-wave3-callers` while its replacement
       `WO-cli-wave3-callers-d` ran alone and hit 35 errors from the missing partners.
     - **A partner with no zone branch** (`zone/<partner>` does not exist).
     - **A partner whose zone branch is past the base and names no request of the set**, on a run this step
       governs. That is the case above, "A partner whose set work has not joined".
     - A partner whose zone branch is at or behind the base counts as present.
     - A repository that cannot be read refuses nothing, and the run takes its usual path.
     - This exit 5 is a refusal, not §28's restore tool fault.
   - **The route for a set's sources** (Coord-land #47602, #47711 and #47740, creator #47697 and #47737; ADR 0219
     and its amendment 2, ADR 0222). The set is checked once, as one pinned composition of its source requests,
     and each source is judged on its own commits. Designer-Wuji confirms (creator #47737) that a `join --with`
     replays the request's own commits above the merge, and that a partner side holding this request's commits is
     replaced by that partner's zone tip. So in a set whose sources hold each other's work, no one source folder
     holds every source's change, and a check in one folder would judge a tree the set does not ship.
     `ccwuji folder refresh` moves zone folders only, and Wuji refuses it for a request (Wuji SPEC-cli), so a
     source request reaches its merge through its join:
     1. Name the set with the source requests' exact names (`codeteam-land <manifest> set <name> <zone>:<wo> ...`).
     2. In each source folder, run `codeteam-land <manifest> join <wo>` once. With its partner sides missing, the
        join calls `ccwuji join --with` each partner, which puts the folder on the composed merge and answers
        moved, exit 3, with nothing joined. Tool-check's off-merge refusal already names this step.
     3. Run `codeteam-land <manifest> tool-check --set <name>` once, with each source's pin,
        `<zone>:<wo>@<commit>`, the commit at its folder's HEAD after step 2.
        - Tool-check makes one detached checkout of the merge of the pins, the same temporary checkout a whole-tree
          tool-check uses, copies nothing into any folder, and runs the check once there. Pins that do not merge
          cleanly are could-not-run.
        - Each source's own diff comes from its own history: its pin against the base `ccwuji status` reports for
          that source, never from the composition. Its findings are judged on its own diff's paths, as any
          tool-check's are. An empty own diff is could-not-run, never a pass (zone/docs/SPEC.md, "An empty own diff
          is not a pass").
        - It records one row per source, keyed by the composition id: the composed tree and each source's own
          patch (its pin against its base, compared byte for byte), never the pins' commit IDs (creator #50333;
          ADR 0247). The rule digest and cctao version key each row, as they key every record (§5 step 1).
     4. Run `codeteam-land <manifest> join <wo>` again in each source. The join takes a source's row only when its
        folder's HEAD has the row's composed tree and the source's own patch is the row's.
        - Taking it is a carry, under §1 principle 7's rule for a Tao-check record (vmnkkuot#176; ADR 0274). The
          join appends a carried row for the request, at its folder's HEAD, holding the set row's fields less its
          pins, and prints `join <wo>: tool-check carried; <line>` for each line the unchanged-patch check gives. A
          set row that does not hold is not carried and prints nothing. The join then judges the request as it
          judges any tool-check (§5 step 1).

     No recut is made and no pass is borrowed. A changed composed tree or a changed own patch is a new composition
     id and voids every row: nothing carries by ancestry and nothing is relabelled. A new commit ID over the same
     trees is not a change, and the rows stand: a check runs again only when the files it covers change (charter,
     always-true 7; §1 principle 7, as a Tao-check record already carries on a byte-identical own patch). Each row
     names its own source, so no source passes on another's diff. Three cases follow from that rule (creator #47769
     and #47770, Orc-Dan #47782; ADR 0222 amendment 1; ADR 0247):
     - **An earlier member joins.** A joined source's pin is the commit its join put on its zone. When the join
       changed no tree, whether plain or replayed onto a zone whose own content did not change, the composition id
       is unchanged and the other rows stand, even though the commit IDs are new. When the replay brought in
       content the zone gained meanwhile, the composed tree is new and every row still unused is void.
       `tool-check --set` then runs again on the remaining sources' pins and the joined commit. A source already
       joined needs no new row. A remaining source that a forward partner move puts on a new merge with new content
       (step 3) has a new composed tree anyway.
     - **A path more than one source changes**, a shared `Cargo.lock` included. No file belongs to one source. A
       path is judged in the row of every source whose own diff changes it, on the lines each one's own diff
       changes. The composed file must come from a clean merge of the pins, with no hand resolution, so no line in
       it is the composition's own. Pins that conflict on it are could-not-run, and the refusal names the paths.
       The fix is ordinary work: the source whose folder already holds the other's side commits the merged file,
       a regenerated lock file for example, as its own change, and the set is checked again on the new pins.
     - **Nothing is approved outside a row.** A source with no passing row for the current composition id does not
       join, and no partner's pass, own-folder record or earlier composition stands in for one.
   - **A source that cannot rejoin.** A source dropped with `folder-remove --drop` (its tip under
     `refs/wuji/dropped/`), or one whose folder is gone, has no folder to put on the merge. Its work comes back only
     as a new request, which is a new identity (§4 step 1):
     1. Name the set again with the new request's exact name (`set`), so no stale name is left (step 4, "A set it
        cannot run whole").
     2. Cut the new request on its zone, `--with` its partners. Its work is committed in it again as its own
        commits, which may name the dropped tip they came from in a trailer. Nothing carries over from the dropped
        tip, and nothing is relabelled.
     3. Each partner whose folder still holds the old request's commits runs its `join` once, as in step 2 of the
        route above. That puts it on the merge of the renamed set's sides, which no longer hold the old commits.
        Until then those commits sit in the partner's side under another identity, the Jin #25690 case.
     4. The set's composition check (step 3 of the route above) then runs on the new pins, and every member's G1
        runs fresh on the composed tree.
   - **Unrelated work still runs alone.** A member zone whose joined work carries no order the set names, while
     every order the set names in that zone is still open, runs the plain G4 as before (step 4's first sentence;
     ADR 0185). Its squash lands alone (step 5). Only a stale name refuses. Otherwise a set would hold a member
     zone's unrelated work, as a21-pair did at Xiu (ADR 0159).
5. **Stage 4.** Each member makes its own squash from its own zone's changes (§7 step 1), and Kong approves each one by its change ID. G5's check that a squash would merge onto integration is made with its partners' squashes merged too. A member's approval waits for none of its partners, but Nagatha takes no member until every member is approved. This is about approval only. The member's G4 before its squash still needs its partners' set work joined (step 4).
   - **Only the work orders it names** (Coord-land #33488, Orc-Dan #33493; creator #35335; ADR 0159). A member zone's squash is a member of the set only when it carries a work order the set names, read from its `Request:` lines; it then carries the rest of its zone's joined work with it. A squash of a member zone that carries none of them lands alone, as any squash, and the set never holds it back. At xiu on 12-12, set a21-pair (cli and refactor) held cli's unrelated approved squash while refactor's was unapproved.
6. **Stage 5.** The set is one batch, or one part of a batch, landed in the set's order, with each member merged in turn (§8 step 1). In a batch it takes the place of its latest member's approval, since §8 step 1 merges in approval order and step 5 makes the set takeable only then. Because no member compiles alone, the set goes back whole:
   - G6 marks a member conflicted: each member goes back to its zone, integration stays where it was before the set, and the rest of the batch goes on.
   - G7 traces a failure to a member: each member goes back to its zone, with the failures by file and line sent to the zone that owns the failing code; the rest of the batch lands through G8, as §8 step 3 says.
   - **Who keeps an approval** (Coord-land #29761, with Kong). Going back whole takes the set out of the batch; it does not void every member's approval. A member the failure is traced to is sent back and loses its approval, as any squash does (§7 step 3). A member it is not traced to, such as a partner whose own diff touches none of a failing check's cover (§8 step 3), keeps its approval at its commit and waits, approved, for the set to come back, as a withdrawn member's partners do (step 7). Every route of the send-back does the same. If the rework changes the partner's own squash, that new commit needs Kong's approval as any edit does (§7 step 4).
7. **A withdrawn member** (§7 step 6) holds the others: they wait, approved, until the orchestrator names the set again or ends it. An ended set's squashes are reworked to land alone.
8. **When a set ends.** No request is retained through integration (creator #52660 and #53107, from Bob's 12-25 lifecycle; ADR 0261). A set releases each request it names when that request closes at its zone's push read-back (§5 step 6). The request's folder then goes, as any closed request's does, and no request waits for a squash, a landing, an integration run or a publish.
   - **The set itself stays open through its partnered landing** (creator #55865; ADR 0261 amendment 2). The set ends when every squash that carries one of its requests has landed at G6, together in one batch (§8). Closing or removing a member's folder never ends it. Only its record stays: its members, pins and composition rows, which the partnered squashes and their landing read. It holds no folder, no request and no partner merge, and nothing waits on it except the next set in its zones (step 2).
   - **The orchestrator ends a set early only to abandon its work** (`codeteam-land set --end`): when the partnered change is given up, not to free a zone sooner. An end after the joins and before the partnered squashes land loses the partner evidence they need. At Jin on 12-25, store-version-set was ended that way and had to be named again.
   - This replaces two earlier ends: at each named work order's publish (creator #35335; ADR 0159, ADR 0171, ADR 0175), and at the last member's close (ADR 0261).
   - **Members still land together.** A squash belongs to the set when any of its commits carries a `Wuji-Request:` line naming one of the set's requests, so it lands with its partners, not alone (Moot's olruxwxt landed without them; Coord-land #37156; ADR 0170). The landing reads that from the commits and from the set's record, still open at the landing, and never from an open request. The end after the landing retires the record to `<set>.retired.json`, as a closed request's record is retired. So the guard against a member landing alone (S-107) holds with every request already closed.
   - **A released request stays released** (creator #53106 and #53107, from the 12-25 partial release at Ting, graph-jobs-develop; ADR 0261). Once an end, a partial end or a close has released a request from a set, no later join, zone move, replay, recut or automatic step re-attaches a partner merge to it or counts it as a member again. Only a new `set` naming it explicitly does. An end that releases some named requests and refuses others (a live lead, a conflict, a folder that is not a repository) records each request's outcome, released or kept with its reason, and leaves each released one released. The rows prove the mixed outcome: a released request's next join is plain and carries no partner work.
   - **An end releases the partner merges of the requests it names, and no others** (Coord-land #42448, ADR 0171; amended by creator #41492 item 2, from Jin #41382, and land #43015, ADR 0176). Every partner merge comes from a named set (step 2), but not always from this one: a request in a member zone that this set does not name, cut `--with` under another set or before step 2's refusal, keeps its partners, since this set's end says nothing about what that request needs. So ending the set takes off every partner merge of each request it names; only a conflict keeps one, as below. No flag keeps a partner. A named folder that still needs a partner afterwards is named in a set again, then joined. The release prints one line per partner merge it removed, naming the folder and the partner, so the coordinator sees it.
   - **A dropped partner holds nothing** (vmnkkuot#70; ADR 0272). An end holds, releasing nothing, while a partner request it names has not joined, so the release never takes a merge off work that is still coming. A partner given up with `folder-remove --drop` is retired with its reason and can come back only as a new request (step 4, "A source that cannot rejoin"). It never joins, so it no longer holds the end. A live partner that has not joined still holds it.
   - **No end under a working lead** (creator #45564, from Jin #24400; ADR 0200). Before `set --end`, or a renaming
     that drops a zone, changes anything, it checks each request it would release. When one has a live lead, it
     refuses, exit 5, with nothing moved. A request has a live lead when a process has its working folder in the
     request's folder, the same test §29 step 2 uses for an agent copy. The refusal names each such request and
     folder, and running the command again once those leads hand back ends the set.
     - Taking a partner merge out from under a working lead loses the lead's round. At Jin on 12-23, `set --end`
       replayed attempt-counts-carry-r2 and dropped its pin while its lead was mid-round.
     - Keeping the pin instead would leave a partner merge that no named set holds, which step 2 forbids.
     - A set with no live lead under it ends as before.
   - **A member's open request when the set ends or drops it** (land #24296, Orc-Codeteam-jj #24298 and #25149). Ending a set, or naming it again without a member's zone, first takes the work of each request the set names in the released zones off its partner commits, held requests included; a request it does not name is not touched (ADR 0176). Its committed work goes onto the zone side of its merge, the zone commit that merge was made on, and an uncommitted edit on the partner merge goes with it. So its next join is a plain one and carries no partner's work onto the zone. Step 2 already requires it: each of the lead's commits holds only its own change.
     - **A request that cannot come off.** A request whose work is already conflicted is not moved. When its work, or an uncommitted edit, would conflict on the zone side, the conflicting part goes back onto its partner parents with its tree, and an edit on top of that work goes back with it. Either way the request keeps the set's name, one line names its work order and folder, and the set still ends or is named again. A folder skipped because it is not a repository keeps the set's name too.

## 18. Generated files cross the walls with their inputs

Bob, 2026-11-22 (creator #9478 (1)), from moot's hooks-contract case: tooling changed a hook whose hash is embedded in two files generated into mootx01's folders; the walls stopped tooling from regenerating them, so moot built a three-zone set and tooling's whole zone stalled behind it. "A squash that changes an input may carry the generated files it produces, past its walls, with no set and no question."

1. **The key.** The team manifest lists each generated file with the inputs it is made from:
   ```toml
   [land]
   generated = { "<generated file glob>" = ["<input glob>", ...] }
   ```
   moot's first entry: `apps/mootx01/Sources/MootInstallerCore/Generated/EmbeddedArtifactsV2.swift` and `apps/mootx01/rust/src/embedded/install-bundle-v2.json`, from `tools/moot-packager/Data/canonical/**` (every file there, the hooks and `capability.json` among them) and `packages/kits/AriaMcpKit/Registry/aria-v2-selected-release.json` (the catalog identity behind the server's capability digest), as moot's `tools/moot-packager/regen.sh` makes them; the plugin artifacts it writes into `distribution/plugin/` are its output too, not inputs, while the hand-maintained `distribution/plugin/tests/` and its fixtures are neither. Until this is built, moot runs on a one-off owns entry for tooling in its manifest (creator, `team-moot/team/manifest/moot.toml`).
2. **What crosses.** A request that changes a file matching an input glob may also change the files matching that input's generated glob, wherever they lie, and nothing else outside its walls. The walls let the request write them, so its lead regenerates them in the same request. They go up by Stage 2 and the zone's squash like the rest of its change; no set (§17) is named and no question is asked.
3. **G1 checks it.** Every file the request changes outside its walls must match a generated glob whose inputs match a file the request also changes. Any other file outside the walls fails G1.
   - **Check receipts** (Orc-Codeteam-jj #27678 item 2, land #27829; under Jin 2.0, SPEC-jin-2.0 §14, Bob 2026-12-13, and Kong via shared #34458, Orc-Dan #34461). Jin 2.0 keeps no receipt files in the tree: once a repository's recording has completed, its `validation/jin/` and every `.jin/` folder are deleted. So no file a request adds or changes under `validation/jin/` or `.jin/` passes G1. Each fails like any file outside the walls, so a file a script writes there by hand is caught (Orc-Wuji #27713). A file the request removes under `validation/jin/` passes G1 when two things hold. Its path has a receipt's shape: `validation/jin/<check>/`, then 16 lowercase hex digits and `.json` for a receipt, or `tests-`, 16 lowercase hex digits and `.txt` for a tests list. And `ccjin proven HEAD`, run in the request's folder, exits 0. Jin 2.0 has no receipt or status for one check, so the proven commit is the one thing the walls can ask. Any other exit, or no ccjin found, passes no removal. Land's G1 walls check (`g1_outside_walls`, through `jin_receipts_passing` and `dan.jin.removed_passing`) applies this rule. It replaces the Jin 1 rule. Under that rule, a receipt the request added passed when ccjin accepted its signature. A removal passed when the request's commit still held a receipt of the same check (land #27944; shared's receipts-same-check, Kong #31809). **Plan-check** judges only the request's saved commits, from its base to `HEAD`. The base is the cut point, or, once a join has rebased the request, the point it was last rebased onto, so plan-check never lists another request's files (land's join-sets-record-base, land #33253); it does not check unsaved or untracked files (runtime's plan-check-saved-only, fb5237d9a; Orc-Dan #32141). It calls no file under `validation/jin/` or `.jin/` outside the walls: those are ccjin's, and this rule is applied by G1 and the guard, not by plan-check (creator #32438, required on every team: a `ccjin run` in a request folder replaces receipts, so plan-check failed every request that ran Jin first; runtime's plan-check-jin-receipts, Orc-Dan #32463). This replaces plan-check's earlier sending of `.jin/` paths to the receipt check (Coord-runtime #29270, from Kong's severity 1 on plan-check-receipts-out). This bullet is for a team that tests through ccjin. On any other team no receipt passes, so a file under either path is a file outside the walls like any other.
   - **Deleted files in plan-check.** When a plan exists, a file deleted by the request's saved commits counts as planned if it matches the order's `cut_paths`; expanded-only paths do not count. An explicitly null `cut_paths` uses the zone's owns for a whole-zone cut. Missing, empty or non-list cut paths cover no deletions. A failed git deletion read stops the check.
   - **Three readings of the walls** (Coord-land #29972 and Orc-Codeteam-jj #29966, from Kong's boundary findings on hooks' after-call write check, 7c5d562c). In these three cases G1 reads a zone's walls as the zone guard does, so the guard and G1 give a path to the same zone (SPEC v5.1 §5: "so landing and the guard give a doc to the same zone"):
     - **`orchestrator_owns` comes first.** A path the manifest's `orchestrator_owns` lists is the orc zone's. So it is outside every other zone's walls, even inside the zone's folder, its `owns` or its reference docs, just as it outranks `lane_shared` (§20 step 1).
     - **Where a zone's reference docs live.** A zone's reference docs are the `<ZONE>_*.md` files named for it in `docs/reference`, `docs/_public/reference` or `docs/internal/reference`. A `<ZONE>_SPEC.md` or `<ZONE>_INTERFACE.md` anywhere else is inside its walls only when it lies in its folder or its `owns`. This does not change which file the docs stamp treats as a zone's SPEC (SPEC v5.1 §5, "At landing"). Since ADR 0144 a zone's interface promises are sections of that SPEC, so there is no INTERFACE file for the stamp to cover (land #32796).
     - **`orc`'s G1 has walls,** §2's ZWT row: never a code package. A file the request changes inside a code package folder (one holding a `Cargo.toml`, `Package.swift` or `pyproject.toml`) fails orc's G1, just as the guard refuses the orchestrator that write. The failure names the lane whose area covers the file, or says that no lane does. Generated files and receipts cross as they do for any zone.
4. **Ownership does not move.** A generated file stays in the zone that owns it for routing findings and failures (§8 step 3, §9). Two zones' squashes that change the same generated file meet at G6 like any other shared file.

## 19. Holding back a change that waits on another zone

Bob, 2026-11-22 (creator #9478 (2)): "A zone holds independent work while one change waits on another zone. Today a zone's squash takes everything it has joined, so one dependent change holds all of it. Let a zone squash the changes that don't depend on the waiting one (jj makes that a selection of changes) and keep the dependent one back."

1. **Which change.** A joined change waits on another zone when it compiles or passes only with a change that zone has not yet landed: a set member (§17) whose partners are not ready, or any change that needs another zone's work on origin first. The zone coordinator names it by its change ID; its request's commits are `<held>` (`<first>::<last>`).
2. **The squash.** Stage 4 step 1 takes the selection: `jj squash --from '<origin>..<zone> ~ <held>' --into <squash>`. The kept-back commits are then moved onto the squash (`jj rebase -s <first held commit> -o <squash>`), and the zone's bookmark is set on the last of them, so the zone still holds its kept-back work.
3. **What depends on it.** A joined change whose diff needs the held one's lines makes the squash conflicted. The coordinator undoes that squash (`jj undo`), keeps those changes back too, and squashes again.
4. **G4 again.** G4 passed on the zone with the held change in it, so it runs once more with the ZWT on the squash alone (`jj new <squash>`); then the ZWT goes back to the zone (`jj new <zone>`). Fail: the change it is traced to is kept back as well, or its lead resumed, as Stage 3 step 3 says. Pass: the squash goes to Kong (Stage 4 step 2) and lands like any other.
5. **The held change later.** It stays in the zone and moves onto the new origin when the squash is published (Stage 6 step 2). It goes up in the zone's next squash once what it waited on has landed, or as its set member's squash (§17 step 5).

## 20. Files the lanes share

Bob, 2026-11-30 (creator #22110 (2)), from Tessera: a root `Cargo.toml` that no lane owns falls to the orchestrator, so a lane that needs a new dependency has to hand that line to the orc zone.

1. **The list.** The manifest's top-level `lane_shared` lists paths that any lane may edit, whatever its walls, in the same form as `orchestrator_owns`. When it is absent, it is empty. `orchestrator_owns` still wins: a path on both lists is refused to every lane.
2. **Who sets it.** Creator, as team setup: `lane_shared = ["Cargo.toml"]` in each Rust team's manifest. `Cargo.lock` needs no entry, because the walls already let any lane change a lockfile.
3. **At landing.** Two zones' squashes that both change these files can conflict at G6. A conflict only in `Cargo.toml` and `Cargo.lock` files never sends a squash back, the same entry included: it is resolved at landing (§8 step 1).
   - **At a move, a join or a squash** (creator #30103, REQUIRED, from team xiu: Orc-Xiu #159, #30099; Orc-Codeteam-jj #30113; land's lockfile-conflict-moves). On a Rust team every lane that adds a dependency writes `Cargo.lock`. After the first landing, each other zone's move then conflicts in it and stops, and no seat verb resumes a paused move. So the rule of §8 step 1 holds at three more steps: a zone's move after a publish (§9 step 3), a join (§5 step 2) and a squash (§7 step 1).
     - **What counts:** a conflict only in a lockfile the build writes. The walls count `Cargo.lock` and `Package.resolved` as lockfiles.
     - **What happens:** the step takes the base's lockfile and lets the build resolve the zone's manifests onto it (`cargo metadata --offline` for `Cargo.lock`), then commits the result as the conflict's resolution instead of stopping. The lockfile is never edited by hand.
     - **When the resolve fails:** the step stops on the conflict as before, and its coordinator is told.
     - **What does not change:** a conflict in any other file stops as before. The moved squash's approval goes by §7 step 4, as for any move. The zone's next ZIT run tests the resolved lockfile (Stage 3 step 5).
4. **Shared list files** (Bob, 2026-11-30, creator #22176 (2), from aimodel #21669: GLiClassEdge's squash was sent back for a `tests/lanes.json` conflict). These are files that lanes only add entries to.
   - **Which files:** the manifest's `[land] shared_lists` names them, for example aimodel's `["tests/lanes.json"]`. It is empty when absent, and creator sets it as team setup. A conflict cannot show the tool that a file is an add-only list, so the list names it once, as `lane_shared` does.
   - **What an entry is:** a key of a JSON or TOML table, an item of a list in one, or a line of a plain-text list.
   - **At landing:** a conflict in these files never sends a squash back, the same entry included. It is resolved at landing by keeping both sides' entries (§8 step 1).
   - **Edit rights:** the list grants none. Which lanes may change each file is still the walls' call.

## 21. Approval by the landing tool

Bob, 2026-12-01 (creator #22485, from creator's inventory `~/dev_docs/forge-design/kong-scripted-checks/INVENTORY.md`):
no model decides whether a squash lands. The landing tool approves a squash from what tools can answer, and the model
reviews run after the publish, where they only file findings, and every finding is fix-forward.

1. **Which teams.** A team runs this section when its manifest sets `[land] approval = "scripted"`, which creator sets
   as team setup. Unset (or `"kong"`), Kong's review stands. Mortar is the trial, then every team. On such a team this
   section takes the place of §7 steps 2 to 5 (Kong's review, his fixes, the re-review and his approval). The `review`
   setting (§7 step 3), whether unset (send-back) or `"fix-forward"`, changes nothing there: no seat reviews before
   the landing, so nothing can be sent back, and every finding is fix-forward. §7 steps 1 and 6, and every other
   stage, stand as written.
2. **Approval.** When the zone sends its squash for approval, the landing tool approves it itself, with no seat
   between the squash and Nagatha, once both of these hold:
   - the squash would merge onto integration cleanly (`ccwuji would-merge`, through the history
     port's `would_merge`; the jj path is retired), with a set member's partners merged too (§17 step 5). A conflict only in the
     files §8 step 1 resolves at landing (`Cargo.toml`, `Cargo.lock` and shared list files) counts as clean;
   - on a ccjin team, `ccjin proven` passes on the squash for its zone's unit and zone checks. Its integration checks
     run at G7, after the merge, so none of them can be proven before it.
   - Approved: the approval is recorded against the change ID and the commit ID, and the tool sends Nagatha the
     READY, as §7 step 5 does. Each new commit of the squash, a rework included, is approved again the same way.
   - Not approved: the tool tells the zone coordinator what failed, by the conflicted files or the unproven checks,
     and the zone makes the squash again (§7 step 1). Nothing else sends a squash back before it lands.
   - At G6, Nagatha makes the resolution of a conflict in those files, by §8 step 1's rules, since no review comes
     before the landing.
3. **After each publish** (Stage 6), for each published squash, with the squash's parent as the base.
   - **The team's settings,** in `[land.review]`, set by creator as team setup:
     - `spec_paths`: the folders and files that hold the team's spec. Absent: `["docs/spec/", "docs/design/"]`, the
       two homes the product rules name.
     - `spec_authors`: the zones whose squashes may change a file under `spec_paths`. Absent: that check does not run,
       and the record says so.
     - `co_change`: a table from a code path to the doc paths that must change with it, in the form a cctao co-change
       rule will take. Absent: that check does not run, and the record says so.
   - **Scripted checks first:**
     - `cctao check --kind security --base <rev>`;
     - `cctao rules --loosened --base <rev>`, for a check made looser;
     - **a public symbol changed without its doc:** each public symbol the squash changed, from Tessera (`blast --base`
       or `impact`), whose file lies under a `co_change` key while none of that key's doc paths changed in the squash.
       Until cctao has a co-change rule, land keeps this as a small script beside its interface check
       (`lib/dan/landing/interface_changes/`). Then the pairs move into the team's rule file, and the script goes;
     - **a spec changed by a zone off the list:** a squash that changed a file under `spec_paths`, from a zone not in
       `spec_authors`. Every commit on this machine carries one git author, so the squash's zone is the author the
       check can read.
   - **Then up to three short headless model reviews,** each a fresh run with a tight brief. Each run starts with no
     earlier conversation and edits nothing. It gets the squash's diff against its parent, the squash's zone, the
     finding line form and the severity scale below, and it may read the published tree. In addition:
     - **spec conformance** gets the `spec_paths`, to read the parts of the spec the diff is built to;
     - **spec consistency** runs only when the squash changed a file under `spec_paths`, and checks the changed spec
       lines against the rest of the files there;
     - **security judgement** gets cctao's security findings for the squash.
     - **Where the briefs live:** one file per review, in land's walls, read by the runner. A `.md` file the code reads
       is code (§8 step 5).
     - A run that fails, or returns no line it can read, is named in the landing record. Nothing is filed for it.
   - **Findings.** Each check and review returns finding lines: file, line, severity, and what is wrong.
     - **Severity** runs 1 to 3, as `codeteam-land finding` takes it, 1 the highest. A cctao security error is 1 and a
       cctao warning 3. A loosened rule is 2, and so is a spec changed by a zone off the list. A public symbol changed
       without its doc is 3. The model runs give their own, by their briefs.
     - **Duplicates:** two findings at the same file and line are one. It keeps the higher severity and both
       descriptions.
     - **Filing:** each finding is filed as fix-forward to the coordinator of the zone that owns the code, by §9 step
       7's rules for code findings, a comment or doc finding included (step 4 below). Severity 3 is low, and is batched into one order per zone per day. Severity 1 and 2 are one order
       each. No finding is dropped for its severity. A security finding also goes to the Kong seat, which raises it
       (rule 12).
   - **The squash message's `FIX-FORWARD:` lines** are filed by the publish itself, once, as §7 step 3 says ("The publish files the squash message's lines itself"; ADR 0157). The reviews do not file them again.
   - Nothing waits for these checks and reviews. They are not a gate, and the next landing and Stage 7 go on without
     them.
4. **The Kong seat** keeps only answering questions and raising security findings. Comment and doc fixes, and tests
   in the wrong group, become ordinary fix-forward work for the zone's coordinator (a comment-only request, §4 step 5).
   The request leads' Kong check in Stage 1 (`spec-guard-check`) is unchanged.
5. **Where a tool already answers, codeteam drops its own copy:**
   - **Test selection.** Where a gate picks the tests a change reaches (G1, §4 step 3; G7, §8 steps 2 and 3), on
     every ccjin team the tests come from ccjin's declared coverage (SPEC-tatertot-stage5 §1). What each gate runs is
     unchanged; only who picks the tests changes. Tessera, whose product name is Code Chi Ting and whose tool is
     `ts`, picks none: "Ting guides investigation; it does not decide which tests run until its answers are proven
     complete" (Bob, 2026-12-02, creator #23385, from an outside review of Ting). It stays in step 3's checks as information, such as the public symbols a squash changed and their
     callers, and is never a reason to skip a test.
   - **Layer direction.** `layer_violations` (`lib/dan/landing/review/layers.py`) retires once each team's rule file carries
     its layer rules (`cctao rules`), which the team's tooling lane writes. Until then it stays for that team.

## 22. The hotfix lane

Bob, 2026-12-01 (creator #22623 (A)): a fix that cannot wait for the queue ships at once. His example: moot is a week
into a feature build when a security fix is found. The fix ships through the hotfix lane, and the Backporter releases
it without waiting for the feature.

1. **Who and what.** `codeteam-land <manifest> hotfix <commit>`, on every team. Only creator and the team's
   orchestrator may run it; the tool refuses anyone else. `<commit>` is one commit holding the fix, with the base as
   its parent. A commit made on an older base is rebased onto the base first, and a conflict refuses the hotfix,
   naming the files.
   - **How the tool knows its caller:** by `CODETEAM_SESSION`, as the landing commands that record who ran them do.
     `orc` is the team's orchestrator, and `creator` is creator, who sets it on the call when its session does not.
     Any other value, or none, is refused with a line naming who may run it. The check stops a wrong caller by
     mistake; it is not a security boundary.
2. **What it skips.** It waits for no queue and no batch, and nothing reviews it before it publishes: no Kong
   approval (§7), no approval by the landing tool (§21), and none of G1 to G7. Squashes that are waiting stay where
   they are and land in their own batch after it.
   - **A squash that is out, approved or not,** is neither rebased nor approved again by the hotfix itself. Stage 6's
     moves after it (step 5) treat it as after any publish. A squash moved with its zone keeps its approval when its
     `jj interdiff` against the approved commit is empty, and is approved again otherwise (§7 step 4; under §21, by
     the landing tool, §21 step 2).
   - **A squash in a running landing** belongs to that landing, which lands again from G6 on the new base (step 4).
     A conflict there with the hotfix sends that squash back like any G6 conflict.
3. **Its checks.** The tool runs only these, in a folder of its own on the hotfix, made as an RWT is and removed
   after. The hotfix is never merged onto integration: its checks run on the base with the hotfix on top.
   - **The compile:** the compile and check steps the team's G7 runs (its manifest's), for the zones whose files the
     hotfix changes. Each port compiles as its team's G7 does, for example a Rust crate's `cargo check`.
   - **The tests of the files it changes:** each changed file's unit tests and every test the hotfix adds or changes,
     as G1 picks them (§4 step 3). On a ccjin team they run through `ccjin run`, which answers unchanged checks from
     their receipts.
   - **A failure refuses the hotfix,** whether a compile, a test, or a conflict rebasing it onto the base. Nothing
     publishes and no folder moves. The caller gets the records and the files, and runs `hotfix` again with a fixed
     commit.
4. **The publish.** The tool moves the base to the hotfix as G8 moves it (§8 step 4): under the landing lock, refused
   when the base is not where the tool last saw it, and pushed as G8 pushes.
   - The ref guard allows the move because the landing tool makes it. The tool records the base's new position, so the
     next landing finds the base where the tool last put it (§14 item 1).
   - Integration follows the base when no landing is running. A landing that is running finds the base moved at its
     G8 and lands again from step 1, on the new base, as §8 step 4 says.
   - The landing record names the hotfix: its change ID and commit, its files, who ran it, and its check records.
   - **Two routes, and only two** (Kong #42599, Orc-Dan #42605; ADR 0171). A hotfix publishes through this verb, whose
     move is `ccwuji publish-hotfix` under the `hotfix-tested` rule (§11), or by hand under Bob's bootstrap rule:
     creator runs `ccwuji publish-hotfix`, then `codeteam-land <manifest> zone-moves` (§9) and `accept-positions`.
     Dan's code holds no other hotfix publish: no Wuji port call publishes one.
   - **A hotfix made by hand gets its published row** (Orc-Dan #42315, Coord-land #42385; ADR 0171). `accept-positions`,
     the one writer for a base that moved outside the tool, writes it: the change ID, which is the commit's
     `Wuji-Change-Id` or, with none, the commit sha; the commit; and its files. The row's zone is the zone whose walls
     own the files; files of several zones, or of none, give `orc`, never a zone named `hotfix`. The row queues a docs
     job (§26 step 1) and gives findings a change to be filed on (step 6), as this verb's record does.
5. **After the publish.** Stage 6 runs as after any publish (steps 1, 8 and 9 included), except for the moves:
   - Every zone moves onto the new base, request folders open or not, and so does every open request folder: its own
     commits go onto its zone's new tip (`jj rebase -s <first own commit> -o <zone>`). For a hotfix only, this
     replaces §9 step 3's wait for a zone's open request folders and §9 step 4's rule that no request folder is moved
     under its lead.
   - A zone running ZITs still moves when they finish, with its folders. A zone with a squash that a running landing
     holds still moves when that landing lets it go (§9 step 3), with its folders. Here that landing is the one the
     hotfix sends back to G6 on the new base (step 2). A zone's move is still refused as §9 step 3
     says: when its own commits are already conflicted, or its tree already holds a `.jjconflict-*` path. Then the
     zone and its folders stay where they are, and its coordinator is told the files. A zone whose commits would be
     conflicted on the new base moves with its conflicts recorded (§9 step 3), and its folders move with it.
   - The move loses no edit in a folder and makes no divergent change while a lead works there. The builder's
     real-jj test proves it: start an edit in a folder, make the hotfix's move, finish the edit, then run a jj command
     in the folder. The folder is stale until that command updates it (§9 step 5).
   - **Who is told.** The tool tells a request folder's lead in three cases, and the notice names which case it is,
     the hotfix's change ID and the files:
     - **dependant:** the folder moved cleanly, and its own changes touch files the hotfix changed. The files are
       those, so the lead fixes what depends on them in its own folder;
     - **conflict:** the folder's own commits hold a conflict after the move, beyond any its zone's commits hold. The
       files are the conflicted ones;
     - **held back:** its zone's move was refused, so the folder stayed where it was; or its zone moved with conflicts
       in the zone's own commits, which the folder now sits on. The files are the zone's conflicted ones, which its
       coordinator resolves first (§9 step 3). In the second case, the resolution moves the folder's commits onto the
       resolved commit.
     A folder that fits none of these is moved and not told.
   - **How the lead is told.** A lead is a subagent and gets no mail, so the notice is left in its folder and shown
     to it once, at its next tool call there. Its zone coordinator gets the same line.
   - **A conflicted folder** is resolved there by its lead, as after a conflicted join, and G1 runs again (§5 step 2).
6. **Review after.** On a team with Kong's review, Kong reviews the published hotfix, and each finding is
   fix-forward by §9 step 7. On a team with approval by the landing tool, §21 step 3's checks and reviews run on it as
   on a published squash. Nothing is sent back.
7. **The Backporter.** On a team with a Backporter (an assistant whose manifest role is `backporter`), the tool then
   sends it one REQUEST with the hotfix's change ID and commit. The Backporter releases that commit on its own,
   ahead of anything else it has waiting and without the work around it on the base; its role text says so. The tool
   does not wait for the release. How the Backporter releases is its own orders' call (`BACKPORTER.md` in its folder).
   The security gate on its move to `main` stands (rule 12, §12); where §12's publisher step is in force, that move is
   `codeteam promote <manifest> <commit> --hotfix`, then `codeteam publish <manifest>` (§12, "The publisher's step
   is code", step 6).
8. **Stage 7** tests the new base as its step 1 says: a run starts when the hotfix changed product code or a
   validation test.
9. **On a team whose history is `ccwuji`,** the hotfix records `hotfix-tested` once step 3's checks pass, and the next
   batch's G7 takes in the functions it changed (§11, "What a publish runs").

## 23. Workshop files are the designer's

Bob, 2026-12-10 (creator #30216, on decision 4 of the Dan gap list: "confirmed"). The charter's "what it does" 4: any
attempt by a floor agent to edit a workshop file fails with an error. The workshop writes the spec and the rules; the
floor builds to them (charter, "How the team is divided").

1. **The list.** The manifest's top-level `workshop_files` lists the workshop paths, in the same form as
   `orchestrator_owns`. On codeteam-jj it is `["docs/design/", "docs/adr/"]`: the specs and the ADRs. Creator sets it,
   as team setup. The rules files live outside the repository, in the team's rules folder, and are creator's to write
   with Bob's yes.
2. **Who writes them.** The docs seat writes the spec files under `docs/design/` and the ADRs' status lines, as §26 step 2 gives it. Apart from that, only the designer writes them: its own session (the manifest assistant whose role is `designer`; the `[seats]` designer name only addresses it, §24.3) and the
   subagents it starts, in the orc request folders it cuts. A subagent of the designer works on the designer's brief,
   and the designer commits and joins what it writes, so it is the workshop, not the floor. This differs from §11's
   landing check, which refuses the integrator's subagents: that check guards who runs a step, while this list
   guards whether the floor changes the rules. The zone guard refuses every floor seat an edit there, the orchestrator and every
   lead included, and says the designer writes it. A path on `workshop_files` is refused to every floor seat,
   whatever `orchestrator_owns` or `lane_shared` says of it. Staff Bash writes are judged against workshop paths and
   request SPEC and INTERFACE files for the write verbs the lane guard recognizes, including `patch` and `git apply`.
   An unreadable staff command naming a protected file is refused. The destructive refusal for a repository root
   applies only when the root holds a `.git` entry.
   - **A diff the guard cannot read** (security fix-forward lruykysn#2, sev 1; Coord-hooks #35373 and #35563; ADRs
     0161 and 0163). Diff input to `patch` or `git apply` that the guard cannot read (a here-doc, a here-string,
     process substitution or a pipe) could write any file. So it is refused to every seat but the designer, the
     orchestrator and the docs seat included, in every folder:
     - every folder of the team's repository, whether or not `workshop_files` is set;
     - a folder the guard cannot know, such as a `cd`, `patch -d` or `git -C` to a variable;
     - a folder outside the repository.

     The diff's own names choose the files it writes, not the folder it is applied in: `patch` writes absolute and
     `../` names from any folder, and `git apply --unsafe-paths` does the same. A diff saved to a file first is one
     the guard can read, and is judged by the files it names.
3. **How they reach the base.** The designer's commits join the orc zone (§5) and go up in the orchestrator's squash.
   The orchestrator carries them unchanged and never edits them. Kong's doc fix already refuses them (§7 step 3), so a
   finding on one is a fix-forward for the designer. A spec change that goes up with a lane's code (§4 step 7) is
   still the designer's commit, riding in the lane's set. For the walls and G1, the paths stay the orc zone's (§18
   step 3).
4. **What stays where.** The orchestrator's own files are its `orchestrator_owns`, worked in its zone folder:
   `teams/`, `scripts/`, the root `tao.toml` and `jin.toml`, `README.md`, and the top-level integration and validation
   tests. Each zone's own `jin.toml` stays with its lane.
5. **Proof.** A ZIT in which the orchestrator's edit of a workshop path is refused with that message, and the
   designer's is allowed.

## 24. Dan ships its agent set, under job names

Bob, 2026-12-10 (creator #30499, answering #30493): "ship the agents scrubbed and they get generic personas no kong
no nagatha etc." Creator checked the plan and approved it as written (#30506). A stranger can set up a team and start
it with no file of ours.

1. **The bundle.** The repository holds `agents-bundle/`: the agents, rules, skills, commands and hooks a team needs
   to start.
   - **agents:** the roles in step 2. Each value the `review` setting takes (§7 step 3) has its variant: unset,
     which sends back, and `"fix-forward"`, the default for a new team. `review` has no other value; any other is
     read as unset.
   - **rules:**
     - `global.md`, scrubbed.
     - `crew.md`, generated from the names in step 2.
     - A `product.md` and `team-layout.md` template that `init` fills in from the manifest. The new team's owner
       writes the rest.
     - Dan's own charter is not shipped.
   - **skills:**
     - Shipped: codeteam-shared, handoff, zone-tests, git-worktree, comments, coding-rules, review-verdicts,
       refocus, small-files, python, rust-cargo, swift, ccjin, code-index, and memory (the catalog's moot-memory,
       renamed under step 4.6). memory is installed only when the memory plugin is present.
     - **Detecting the memory plugin.** `init` reads Claude Code's record of installed plugins,
       `~/.claude/plugins/installed_plugins.json`. The memory plugin is present when an entry there is MOOT's plugin,
       whatever marketplace it came from. Reading that file changes nothing in it (§25 step 4). With no entry, or no
       file, `skills/memory` is not placed. `init` run again after the plugin is installed places it, as step 6's
       rerun does.
     - Not shipped: moot-use (the MOOT plugin ships its own) and the skills that serve one product only.
   - **commands:** seat-resume and start-clean.
   - **hooks:** the effort ladders and the hook entries in `settings.json`.
   - **models:** each agent file's front matter carries its model and effort, Claude models only. The bundle holds
     no separate roster file, since nothing would read one.
2. **Job names.** Every seat and agent is named for its job, never a persona. The agent file names stay; they are
   job names already. `agents-bundle/mapping.toml` holds this table:

   | Seat (session) | Shipped name | Agent |
   |---|---|---|
   | orchestrator | Orchestrator | repo-orchestrator |
   | designer | Designer | repo-designer |
   | reviewer (approves each squash) | Reviewer | spec-guard |
   | lander (lands and publishes) | Lander | integration-builder |
   | publisher (makes code public) | Publisher | (none in the bundle) |
   | coordinator, one per zone | Coordinator-<zone> | zone-coordinator |
   | security reviewer | Security reviewer | security-reviewer |

   | Subagent | Shipped name |
   |---|---|
   | request-lead | Lead |
   | preflight-checker | Preflight checker |
   | test-writer | Test writer |
   | port-coder-1..3, mechanical-coder-1..3 | Coder, Mechanical coder |
   | test-runner | Test runner |
   | change-reviewer | Change reviewer |
   | comment-integrity | Comment checker |
   | spec-guard-check | Reviewer |
   | root-cause-investigator | Investigator |
   | test-scout, test-mover | Test scout, Test mover |

   - **Voices:** no voice skill is shipped, and no shipped file names a persona.
   - **The owner:** where a role sends setup or process requests to our setup seat, creator, the shipped text names
     the team's owner. For a non-owner team with an owner configured, the process-request command uses that team's
     own manifest, as its Send line does, and the `general` channel.
   - **Not shipped:** math-expert, port-mapper, doc-reviewer-fable and bakeoff-worker.
   - **Public docs:** Dan's own public docs use the shipped names.
3. **Seat names in the code.** The manifest's `[seats]` table names the seats:

   | Key | Default |
   |---|---|
   | `orchestrator` | `"Orchestrator"` |
   | `designer` | `"Designer"` |
   | `reviewer` | `"Reviewer"` |
   | `lander` | `"Lander"` |
   | `publisher` | `"Publisher"` |
   | `security_reviewer` | `"Security reviewer"` |
   | `coordinator` | `"Coordinator"`; a zone's coordinator is `<coordinator>-<zone>` |
   | `docs` | `"Docs"`; the docs seat (§26 step 2) |
   | `docs_review` | `"docs-review"`; the docs-review agent of the docs model's trial (§26 step 8) |

   - **One function.** Every seat name is read through one function. No seat name is written out anywhere else in
     the code: a search for the persona names comes back empty outside that table's defaults.
     - **Set or left to its default** (Kong #33405, Orc-Dan #33407). The same module answers whether a manifest sets
       a seat's name itself, with `seat_is_set`. It returns no name and has the same keys as the table, so it falls
       under this rule. A name the manifest sets is not the same as the default: a mail to a peer team by its
       orchestrator's name `"Orchestrator"` finds only a team whose manifest sets that name itself, never every team
       left to the default.
   - **Old keys.** `orc_name`, `guard` and `builder` are replaced by `[seats]` (`orchestrator`, `reviewer` and
     `lander`) and read no more.
   - **A name is not a permission** (Orc-Dan #33047, land #33046). A `[seats]` name says where mail goes and what a
     seat is called. Who may run a step is set where the step is. The `lander` key names the integrator's seat; who
     may land and publish is §8's test, the assistant whose agent is `integration-builder`. Where the two differ, §8
     holds. The Backporter is the `publisher` seat (§12). Creator is not a seat of the team: mail to it is
     codeteam2's route to the setup team, so `[seats]` has no key for it.
   - **Running teams.** Each of our running teams keeps its names by setting `[seats]` in its manifest. Creator sets
     them, as team setup, before the defaults change.
4. **The scrub.** No shipped file holds:
   1. a private path (a home folder, `~/devlop`, `~/dev_docs` or a team folder);
   2. a machine name, our nicknames for machines included: "the quiet machine" ships as "the validation machine",
      the one the manifest's validation tier runs on;
   3. another team's or product's name (a rule that serves one product only is left out, not reworded). The public
      Code Chi tools (Ting, Tao, Jin, Wuji, Xiu) and MOOT are products a team uses, not other teams, and may be
      named;
   4. a model-proxy setting, or a roster other than Claude's;
   5. a ruling by date or quote (the rule stays, as a plain statement; the rules on our harness and on our CodeGraph
      build are left out);
   6. MOOT internals: the private MOOT editions and repositories, estate ids, ports, vault paths, and how MOOT is
      built inside. How a seat uses MOOT's public tools is not an internal: which tool it calls, with what tags,
      locations and link kinds, ships. The shipped files call MOOT "the memory plugin" and name its tools by their
      full names (`mcp__plugin_mootx01_memory__…`). The catalog's moot-memory skill ships as `memory`;
   7. a persona name;
   8. a citation a stranger cannot follow: a section of our spec, an ADR, a message number or a work order. The
      export drops the citation and keeps the sentence it supports.
   The export ends by running the Publisher's private-terms list over the bundle. One hit fails the export and
   writes nothing.
5. **Export, not copy.**
   - `scripts/export-agents <catalog>` builds `agents-bundle/` from the agent catalog, with the names in
     `mapping.toml` and the scrub in step 4.
   - It writes `agents-bundle/manifest.json`, holding the catalog commit and each file's source: the path in the
     catalog it was built from (`skills/moot-memory/SKILL.md` for the shipped `skills/memory/SKILL.md`).
   - It is rerun when the catalog changes. The bundle is committed; using it needs no catalog.
6. **init installs it.** `init` on a manifest with no `claude_source` installs `agents-bundle/` into the team's
   `team/claude` (agents, skills, rules, commands, hooks) and records what it placed, as the catalog's install does.
   Run again, it replaces what its record names and leaves every other file alone.
7. **Proof.** The README's first run sets up a two-agent team (Orchestrator and one Coordinator) with `init`, starts
   it with `codeteam2 up` on a machine with none of our files, and shows the real output.

## 25. What Dan changes outside the team, and who says yes

Bob, 2026-12-11, through creator #31188, marked required, replacing "state the defaults": "(1) Backup's push target
is a setting: 'candidate' (the default: a candidate remote/branch set, never origin), 'origin', or 'custom'. With
custom, the installer asks the user for the default target, and ccdan init (codeteam init today) shows that default
and lets the user keep it or override it for that team. (2) The installer asks, harness by harness (Claude Code,
Codex, Cursor and the rest it would change), whether to modify it; the user approves or declines each, the way
MOOT's installer does. Nothing in ~/.claude.json or any harness file changes without that yes. The README's
needs-and-touches block then says what each answer does."

Bob, the same day, on the designer's reading (creator #31212), with these words in the spec: "(a) replaced: the
installer asks the user to name the team's develop, candidate and main branches; any the user leaves blank get those
names, and the installer makes the branches. Integrate pushes to develop; a new promote command pushes develop to
candidate; a new publish command pushes candidate to main. (b) yes. (c) yes, per team. (d) yes." And, through
creator: "backup" is the wrong word for the hourly copy of live zone and request branches; it is specced under a
name that says what it does, apart from the develop, candidate and main flow.

So item (1) of the first quotation no longer holds. Its backup target, with `candidate` as the default, is the "(a)"
that Bob replaced with the three branches of step 2. The hourly copy is now the mirror of step 3 (ADR 0131). A blank
answer there first gave `origin`; since Bob's no-hidden-refs ruling it gives the private mirror, and `origin` is
refused (ADR 0170). Where this preamble and the steps below differ, the steps hold (Orc-Dan #32599, runtime #32597).

1. **The installer.** Dan has an installer, `codeteam install` (`ccdan install` once the program is renamed), run
   once per machine before the first `init`. It asks the questions in steps 2 to 4 and records the answers in a file
   of its own, outside every team folder: `~/.codeteam/install.toml` (shared's choice, cab7be0b; Kong via Orc-Dan
   #31465). The file has three tables:
   - `[harness]`: one key per harness, holding that harness's answer: `claude_code`, and `codex` (§33 step 11).
   - `[branches]`: `develop`, `candidate` and `main` (step 2).
   - `[mirror]`: `remote` (step 3). The installer and `init` offer no `origin` default for it: taking the default
     writes no key, which means the private mirror; a team that wants another private mirror names it, and `none`
     turns backups off (Orc-Dan #40760; ADR 0172).

   Run again, it asks again and replaces the record. `init` and
   `codeteam2 up` read the record. With no record, they say that `codeteam install` has not been run, change no
   harness file, and take the blank answer to every other question.
   - **Per team.** What belongs to a team is asked again for each team. The installer's answer is the default, and
     `init` shows it and lets the user keep it or give another for that team. It writes the answer into the
     manifest. A manifest that already sets a key is not asked for it. With no terminal to ask on, `init` takes the
     installer's default and prints what it took.
   - **Our machines.** Creator runs `codeteam install` on each of our machines before this code publishes, so our
     running teams' starts keep their trust entries.
2. **The team's three branches.** The installer asks the user to name the team's develop, candidate and main
   branches. Each one left blank gets that name.
   - **In the manifest.** `init` writes the names as `base` (develop) and `[branches] candidate` and
     `[branches] main`. `base` keeps its key because every gate already reads it.
   - **Making them.** `init` makes each branch the repository lacks at `HEAD`, the commit checked out (the current branch's tip, or
     the commit itself on a detached `HEAD`), and sets
     up the guard of §12 on `candidate` and `main`.
   - **The flow.** The flow is §12's "The publisher's step is code":
     - integration (G8) publishes to `develop` and pushes it;
     - `codeteam promote` pushes `develop` to `candidate`, and in a repository that ships builds, the push builds the
       signed pre-release that we install and test (§12 step 8);
     - `codeteam publish` pushes `candidate` to `main`, refusing open security findings, and makes that same
       pre-release the release.
   - **Running teams.** They keep their base. Creator gives each one `[branches]` when it switches it to the flow;
     until then `promote` and `publish` refuse on that team (§12 step 7).
   - **Release lines: `[branches] lines`** (Bob's branch standard, 2026-12-22; Designer-Dan #41994 and #42019;
     shared's reader `dan.manifest.branch_lines`; ADR 0208). A team with more than one release line lists them:
     `lines = [{develop = "develop-1.x", candidate = "candidate-1.x"}, ...]`.
     - **The form.** `lines` is an inline array, and a `[[branches.lines]]` or `[branches.lines]` header is refused.
       It holds one table per line, and it is never empty. Each table has `develop`, a non-empty name that no other
       line repeats, and may have `candidate`, a non-empty name. A line may not name `main`: `main` stays one flat
       `[branches] main` per team. At most two lines name a candidate.
     - **`lines[0]` is main's line,** the one `main` is published from. When `lines` is set, it is the record:
       `base`, which must be present, and any flat `[branches] develop` and `[branches] candidate` must equal
       `lines[0]`'s values. Where `lines[0]` has no candidate, the flat `candidate` must be absent. The manifest
       check refuses a mismatch and names both values, so the same branch is never written two ways.
     - **With no `lines`,** the team has one line: `base` (`main` when absent) with the flat `[branches] candidate`.
       That is the reading before this bullet.
     - **Each line's zone branches.** They are named once, when the line opens, and never renamed. The team's
       existing line keeps `zone/<zone>`. A line opened later uses `zone/<line>/<zone>`, where `<line>` is its
       develop name's suffix (`2.x`, `1.2.x`). It is never written with `@`, which jj reads as a remote bookmark.
       Readers take a line's zone branch from the line, never from its position in `lines`.
     - **G8 publishes each landing to its own line's develop only.** On a team that follows its base (§9 step 8),
       only G8 on main's line moves the live checkout and owes the restarts. A team under §12's publisher step
       follows `main` at publish already, so for it nothing changes.
3. **The mirror.** Every `mirror_min` minutes (60), the loop copies the team's live zone and request branches, and
   its local `zone-replay/` and `checkpoint/` refs, to the remote named by `mirror_remote`, under
   `refs/backup/<branch>` (loop's backup-mirror-replay, zone/loop 72ef59356; ADR 0261). Each of those is work a
   recovery may need.
   - **The integration branch too, and no legacy heads** (creator #53155, Coord-loop #53178; ADR 0261 amendment 1).
     Under v5.5 the mirror also copies `integration`: a landing in flight lives only there until G8. It pushes no
     `lane/*` head and no `exchange`, which are v5.4's and have no live work under v5.5. The `refs/backup/lane/*`
     copies already on a mirror are left where they are; patrol lists them apart as legacy, and Dan deletes none.
   - **One zone-head test** (house rule 1). A ref is a zone head when its name starts with `zone/`, `zone-replay/`
     or `checkpoint/`. That is one predicate, in shared, the lowest kit every reader reaches, and the mirror, the
     audit, the sweeps, the zone guard and Wuji's flow read it there. Today runtime (`dan.runtime.is_zone_head`) and
     loop (`_ZONE_PREFIXES` in `runtime_backup_branches.py`) each hold a copy, and the hooks and wujiflow zone rules
     their own. Each is repointed to shared's predicate once it publishes. §32 replaces it (Bob, 2026-12-23): on a team where
   `ccwuji save-push` is live (`[v2] save_push = true`), this step stops, and its local sweep moves to cron (§32
   step 7).
   - **What it is not.** It is a copy for recovery, kept apart from the develop, candidate and main flow. It never
     writes `refs/heads`, and never `develop`, `candidate` or `main`. Restore from it with `git fetch <remote>
     'refs/backup/*:refs/heads/restored/*'`.
   - **The remote** (Bob's no-hidden-refs ruling, 2026-12-20, creator #38308 and #38350; runtime, shared and loop
     #38321; Orc-Dan #38324, #38352, #38569, #39192; ADR 0170). Backups never go to `origin`. `mirror_remote` is a
     remote name or a URL. Unset or blank, it is the private bare mirror
     `omega:/Volumes/ColdStorage/backups/<repo>-backup.git`; `init` writes no `mirror_remote`. A `mirror_remote` that
     is `origin`'s repository is refused: the same repository, not the same string, so host, owner and name are
     compared with `.git` dropped and case ignored, and an ssh URL for an https origin is caught. One reader resolves
     the key (`backup_remote`), and every user of `refs/backup` (the backup writers and readers) gets the same
     answer. `local_only = true` turns the mirror off, and so does `mirror_remote = "none"` (Orc-Dan #40536; ADR
     0172).
   - **Names and paths it refuses** (runtime, Orc-Dan #40826; ADR 0172). A remote name the repository does not have
     is refused as `INVALID_MIRROR`, naming it. A bare relative path is refused with one fault line naming it: a
     relative path means a different folder on every machine and from every working folder, so the team names an
     absolute path or a URL.
   - **How a remote is shown** (decision needed dan remote-display; ADR 0263). Every remote URL that Dan prints (patrol mail, the patrol's BRANCHES lines, fault lines, `branch-audit`) goes through one function, `dan.model.without_credentials` (house rule 1). No password or token reaches any of them.
     - Every remote drops everything from its first `?` or `#`, since a token can sit there (`git://host/repo?token=…`, `user@host:repo?tok=…`; ADR 0263 amendments 1 and 2). For a URL with a scheme that is its query and fragment. The scp form follows the same rule, since a repository path holding a `?` or `#` is too rare to be worth printing a token for.
     - In a URL with a scheme, everything between `//` and the last `@` is dropped, wherever that `@` sits (ADR 0263 amendment 2). A password holding an unescaped `/` (`https://user:pa/ss@host/repo`) then never prints. The cost is a rare true path holding an `@` (`https://host/repo@v1` prints `https://v1`), which is the right trade for display text. The one exception is an `ssh://` URL with a single `@`: its user stays when it is the plain name the ssh bullet below allows.
     - A remote with no scheme is read by git's own rule (ADR 0263 amendment 3). It is a local path when it holds no `:`, or when a `/` comes before its first `:` (`/srv/a@b:c`, `./x:y`). Otherwise it is the scp form, whatever its first character, so `.TOK@host:o` is scrubbed as scp. A local path drops everything from its first `?` or `#` (`/srv/r?tok=…` prints `/srv/r`). It also drops everything up to its last `@` (`ZQ/x:pw@host:o` prints `host:o`; ADR 0263 amendment 4).
     - **Free text** (a fault line, a mail) goes through the same function, word by word, with the same one git rule, and keeps no slice rule of its own. A word that starts with `/`, `./`, `../` or `~/` is read as a local path, so it drops from its first `?` or `#` (amendments 4 and 5). A path word may also start just after a break mark inside a word, `:`, `(`, `[`, `{` or `=`, as in `url=/srv/r?tok`. Other words with no `@` and no scheme stay as they are (`C#`, `#12`).
     - **A shape this list does not settle** is read the way that prints less (amendment 4). The function's owner decides it in its commit's `Chose:` line and adds a row, with no designer turn. A display string that is plainer than it could be costs nothing, and a printed token cannot be taken back.
     - `http://` and `https://`: all userinfo is dropped, the user as well as the password, because a token can sit in either slot (`https://TOKEN:x-oauth-basic@host`, `https://x-access-token:TOKEN@host`).
     - `ssh://` and the scp form (`user@host:path`): a lone user is kept only when it is a plain name, since an ssh login names an account and carries no secret. A plain name is 1 to 32 characters: a lowercase letter or `_` first, then lowercase letters, digits, `_`, `-` or `.` (`git`, `deploy`, `bob`). Any other user is dropped, so a token in the user slot (`ssh://ghp_…@host/repo`) never prints (ADR 0263 amendment 1). Any password is dropped, so `ssh://user@host/path` and `user@host:path` print the same remote.
     - Any other scheme with userinfo: all userinfo is dropped. A local path is shown as it is.
   - **Published heads are another remote.** Reading and deleting the team's published `refs/heads` (the request
     resume, the branch sweep and the accepted-branch cleanup, through `mirror_target`) is not a backup: it reads the
     remote the team publishes its branches to. Its key is `heads_remote`, a remote name or a URL; unset or blank, it
     is `origin`. It never reads `mirror_remote` (runtime #40218; Orc-Dan #40219; ADR 0170). `heads_remote = "none"`
     turns those reads and deletes off, as `local_only` turns both keys off. The branch audit and the patrol
     (`branch_refs`) read `heads_remote` through the same one reader, and nothing reads `origin` directly (Orc-Dan
     #40536; ADR 0172). On a machine that cannot reach omega, a backup push that fails
     is one fault line (§28 step 5), never a stop.
   - **Leaving origin.** A one-time sweep copies `origin`'s `refs/backup/*` to the private mirror, reads them back,
     and deletes from `origin` only the refs whose sha matches.
   - **The sweep.** The same job deletes landed branches here and on the mirror's remote, as before.
   - **Every part of the run is bounded** (Coord-loop #44808, Orc-Dan #44797, the omega mirror incident; ADR 0195).
     The mirror run is one Python job in the loop, not a shell string. It runs each git push, each per-branch retry and
     the sweep as its own child through the loop's process adapter, and each child has a deadline (§28 step 3). A child
     past its deadline is killed with its whole process group. The whole run has a budget too, so a run ends before the
     next one is due.
     - The run holds one lock per repository and remote for its whole life. A run that finds the lock held waits for
       nothing: it skips that hour with one line, and the next run pushes again.
     - The record of the last successful mirror is written only after a push that completed. A run that was killed,
       or that ended with a branch not pushed, writes no success.
     - A run or a child past its deadline is one fault line `mirror-overrun` (§28 step 5), never a stop. Since every
       push is forced, the next run's push carries what the killed one did not.
   - **The audit** (`branch-audit` and the patrol; runtime fb5237d9a). It lists only real gaps in the mirror:
     - **Zone heads** (ADR 0259; decision needed dan zone-backup-reporting, from runtime-keeps-zone-heads). A zone,
       `zone-replay` or checkpoint ref, local, on the remote or under `refs/backup`, is never listed as a leftover,
       as stray or as `sweep due`, and never swept (§5 step 6, "Protected"). A zone head is what
       the one zone-head test above says: a local `zone/`, `zone-replay/` or `checkpoint/` ref (ADR 0261). A zone
       head whose `refs/backup` copy a landing or replay has rewritten is not listed at all: the next hourly push is
       forced and carries it, so the line asked nothing of anyone. A zone head with no `refs/backup` copy on the
       mirror after a mirror run that recorded success is listed as unmirrored, since that is a real gap: the run
       skipped it.
       Whether the GitHub zone branch matches is not the audit's: the zone push reads it back and writes
       `zone-push-<outcome>` (§5 step 6);
     - **The integration branch** (decision needed dan patrol-integration-line; ADR 0261 amendment 2). It is listed
       by the same rule as a zone head, and by no other. It is never listed as a leftover, as stray or as `sweep due`.
       A `refs/backup/integration` copy a landing has rewritten is not listed, since the next forced push carries
       it. It is listed as unmirrored only when the mirror holds no copy after a mirror run that recorded success.
       Where integration stands against the base is the landing's to report, not the audit's: every failed step
       already sends integration back to origin (§8);
     - `main` and `candidate` are never listed as not mirrored, since the mirror never copies them;
     - a finished order's `refs/backup/wo/<order>` is kept on the backup mirror as a recovery copy and reported once
       as `HELD ON PURPOSE` (shared `BranchLeftovers.held`), never as a leftover; `sweep due` still shows the last
       hour's. A live order's backup is not listed (creator #62972; ADR 0290). With the mirror off (`mirror_on`
       false) the audit reads no `refs/backup` on the mirror: copies left from before the switch stay there,
       unlisted (ADR 0291);
     - a git read that fails ends `branch-audit` with exit 2, naming the git command, and is never read as an empty
       answer.
   - **Old keys.** `backup` and `backup_min` were replaced by `mirror_remote` and `mirror_min` and are read no more.
     A manifest that still says `mirror_remote = "origin"` is refused, as above, and an old `mirror_remote = ""` now
     means the private mirror. Creator sets each such team's keys one by one (team setup): `heads_remote = "none"` to
     keep a team's published-heads reads off, and `mirror_remote = "none"` only for a team that should have no backup
     (Orc-Dan #40536; ADR 0172).
4. **Harness by harness.** The installer lists each agent harness on the machine that Dan would change: today,
   Claude Code, whose `~/.claude.json` trust entries `init` and `codeteam2 up` write. For each one it says what Dan
   would write there and asks yes or no. Both writers obey the answer.
   - **With no, nothing in that harness's files changes.** `init` and `codeteam2 up` write no trust entries. Each
     agent then stops at the harness's own trust prompt the first time it starts in a folder, and `init` prints the
     folders that will prompt.
   - **The same holds for every harness.** A harness Dan learns to drive later is added to the installer's list, as
     Codex is (§33 step 11). Nothing in its files changes without the user's yes to that harness.
5. **The README.** The README's "What it needs and what it touches" block names the installer's questions and says
   what each answer does. It replaces the table of the defaults.

## 26. Docs follow what landed

Bob, 2026-12-11 (creator #31380, required, highest priority): "docs chase reality and don't block progress", and "any
re-test or re-check must defend that it prevents an unrecoverable error" (§1 principle 7). The docs are written after
a squash lands, from what landed, by one docs seat per repository. No code waits for them unless the team asks for that
at promote or publish (step 5).

1. **The docs queue.** Each repository has one queue, `<team root>/land/docs-queue.jsonl`, one line per job. G8 adds
   one job per squash it published, in landing order. A job names the squash's change ID, its commit, and the request orders it carries. A
   job's commit is that squash's own landed commit, the `landed` of its published row: its land merge on integration, or
   the squash itself when it fast-forwarded, or the hotfix commit. It is never the publish target that a batch's members
   share, so the docs seat reads `<commit>^1..<commit>` and sees that squash alone (land ff-docs-job-commit, 26c5dcea0;
   Orc-Dan #50589; ADR 0248). A single publish's landed commit is its target. A
   hotfix (§22) adds a job the same way, and so does a squash `accept-positions` records with its trailers (§22 step 4,
   "A hotfix made by hand gets its published row"; Coord-land #42859, ADR 0173). The docs seat's own commits (step 3), and the landing tool's own cuts (§8
   step 6), add none. The docs seat's squash is identified by its `docs:<request>` zone key or an approval at its
   commit whose `how` is `docs-seat` or whose zone is a `docs:` key; it is recorded as landed instead of enqueuing
   another job. This applies on each publication path, including `accept-positions`.
   - **A published squash is found from the landing records, never from a squash ref** (creator #49027, from
     Dan 2.x #49017; ADR 0233). After a publish the zone's squash ref (`refs/wuji/squash/<zone>`) moves to
     the next squash or is cleared, so a change ID resolved through it later names the wrong commit or none. Every
     step after G8 that needs a published squash's commit takes it from the persisted records: the docs job's own
     `commit`, or else the published row that names the change ID. That covers the docs job, `docs-land`'s note, the
     docs-landed row, the docs review and an ADR's status line. It covers `codeteam-land show <change>` too, whoever
     runs it (Orc-Dan #49074). A change a squash ref still names resolves through the ref, as before. A change no
     squash ref names is looked up in the published rows. `show` prints the row's `landed` commit, the member's own
     merge on integration, as its diff against its first parent, which is that change alone (Orc-Dan #49083, from
     Coord-land #49078). It does not print the row's `commit`: that is the base tip every member of a batch shares, so
     its diff is the whole batch. Rows that agree on `landed` count as one, and rows whose
     `landed` commits differ are refused, as above. The fallback sits in the
     landing tool's `show` command, since the history layer under it cannot read the landing records. The match is exact, on the whole change ID, and a
     prefix matches nothing. When the records give no commit for the change ID, or more than one, the step refuses,
     exit 5, naming the change ID and each commit found, and writes nothing. It never guesses from a ref, a branch tip
     or a commit message. A row with no `Wuji-Change-Id` is named by its commit sha, as the stamp names it (§8).
2. **The docs seat.** One seat per repository, named by the key `docs` in the manifest's `[seats]` (§24.3), takes jobs
   first come, first served. The loop starts the seat for each job that waits, one job at a time.
   - When adding the docs seat to a manifest, Dan leaves the manifest unchanged if an assistant already has
     `agent = "docs"`. It also leaves it unchanged if the existing `[seats]` `docs` value names a different seat.
   - **Coalescing.** Consecutive jobs whose squashes touch the same files are taken as one job.
   - **What a job does.** It reads the squash's diff and its request orders, and makes the docs match what landed:
     the whole docs set: the SPEC files, the README, the examples, the ADR status lines (step 4), `llms.txt`,
     `AI_START_HERE` and every other doc file it writes. It writes no hand-written INTERFACE file (Bob, 2026-12-11,
     creator #32343: "SPEC and README" was his shorthand for the whole docs set). It changes nothing else, and it
     decides nothing about the product.
   - **One written document per zone: the SPEC** (Bob, 2026-12-11, creator #32263). A zone's interface promises are
     sections of its SPEC: what a call guarantees, what it refuses, and what other zones may rely on. There are no
     hand-written INTERFACE files. The public surface, the names and signatures, is generated from the code: by Ting's
     `ccting interface` once it ships (step 9), and until then by `scripts/interface_extract.py` into
     `docs/interfaces/<lane>.md`, which nobody edits by hand.
   - **Its commit message.** It is one line, since `ccwuji save` takes one sentence and refuses a line break:
     `docs: follow squash <id> (request <name>)`. A coalesced job names each squash in that form on the same line,
     separated by semicolons. A squash that carries several requests names each, separated by commas (Orc-Dan
     #32779, runtime #32778).
   - **Its model.** The docs agent's front matter carries the default, until a bake-off picks one (§24.1). The
     manifest's `[land] docs_model` overrides it for that repository, and it may name a local model.
     - In the shipped bundle, the default is `claude-haiku-5-5`, the fleet's Haiku (creator #31690), because §24
       step 1 ships Claude models only.
     - On our teams, the docs seat runs on `gpt-6.1-terra` at medium effort, and the review in step 8 checks it (Bob,
       2026-12-11, creator #31867). A `gpt-*` model runs as any `gpt-*` seat does, under the manifest's
       `gpt_context_tokens`.
   - **Its walls.** Creator writes the docs agent's file, on the catalog side. Its walls are the files a job may change: `SPEC*` files anywhere,
     the `README*` files, the examples, the status lines of the ADRs under `docs/adr/` (step 4), and the other doc
     files of the docs set, such as `llms.txt` and `AI_START_HERE`; never an `INTERFACE*` file. For the
     spec under `docs/design/`, the zone guard lets it write a workshop file (§23 step 2).
3. **How docs commits land.** A job commits in a request folder the landing tool cuts for it from the base. The tool
   cuts it with `--staff-as-orc`, with no goal and no done (§4 step 1). The landing tool approves the commit itself,
   with no review, as §21 step 2 approves a squash. This holds whatever the team's `approval` setting. The commit is
   comment-only by §8 step 5, so it skips G7, and it crosses no zone, so it lands at once (§8). An example the code
   compiles or runs is code by §8 step 5's exceptions, so a job that changes one runs G7 like any squash. It still
   has no review. G9 runs no full build for a docs commit (§10 step 1).
   - **The seat lands its commit with `docs-land`** (runtime #34557, `roles/docs.md` step 7 in runtime's
     docs-role-docs-land; land's `cmd_docs_land`). After `ccwuji save` in its folder, the seat runs
     `codeteam-land <manifest> docs-land <wo>`:
     - It squashes the request alone (`ccwuji squash orc --only <wo>`) under zone/orc's ZIT lock. Then it approves
       the squash by the docs-seat rule above, which saves the approval and sends the builder READY.
     - Exit 0: approved. The seat goes on to close the job (`docs-done`).
     - Exit 5: refused. The folder is not a staff-as-orc cut, or there is nothing to land, or the rule refused the
       squash. A squash is refused when a commit is not `docs: follow squash …`, or it is not comment-only, or it
       does not merge onto integration cleanly; that squash is withdrawn (`ccwuji withdraw orc --only <wo>`).
       A docs squash already on integration in a landing in flight is never withdrawn or re-approved, as §7 step 6
       and ADR 0232 hold for every squash there. `docs-land` refuses it, exit 5, naming the landing, before anything
       moves, and its approval stands (land's `waiting_landing`, as `squash-withdraw` uses; vmnkkuot#37; ADR 0272).
     - To check the request commit subjects, it excludes both the squash's first parent and the recorded zone boundary
       from the source history. A boundary behind, ahead of or diverged from the first parent is accepted when they
       share history; a boundary with no common history makes the tool withdraw the squash and refuse, naming both.
     - Exit 1: a ccwuji, git or value error.
     - On exit 5 or 1 the seat sends the orchestrator a BLOCKED request with the output and stops (runtime's
       `Chose:` line).
     - The loop ends an in-flight docs job when the seat's own `docs-done` moves the done watermark to or past it;
       the end of the seat's turn alone does not close it. While the job remains open, the loop logs one deduplicated
       waiting line: `docs: <seat> is away; job N waits` while the seat is away, or `docs: job N waits for <seat>'s
       docs-done` after its turn ends without `docs-done`. A refused job stays open and holds the queue.
     - This replaces the interim flow, used until Wuji's `squash --only` shipped (land #31841; Kong #31940). Under
       it, the seat joined its folder into the orc zone, and its docs commits went up in the orchestrator's next orc
       squash under Kong's approval.
   - **Withdrawing a docs squash.** `squash-withdraw docs:<request> --reason <why>` handles the docs request's squash under zone/orc's ZIT lock, preserving it under `refs/archive/squash/<change ID>` and dropping its review. It refuses a squash on integration waiting for its verdict, as for other squashes.
   - **Closing docs folders.** `codeteam-land <manifest> docs-close`, also run after publication and after `accept-positions` records a published row, reads back the base tip from the checkpoint remote, or from the local repository when the remote is off. For each live docs cut named `docs-*`, it closes and removes the folder only when the latest approved docs commit is contained in that tip and the folder has no unsaved or later work and no active holder. A withdrawn docs squash's folder can also be removed after the safety checks, with its dropped refs preserved. Unapproved, unpublished, dirty or otherwise unsafe folders are named and kept. A failed read-back closes none; a kept folder leaves the command at exit 6, and a failed read-back exits 7. The close does not run `tingclean` or `ccting uninit`.
4. **ADRs are work orders.** The designer writes an ADR with the status line `accepted, not built`, and the
   orchestrator cuts code orders from it.
   - **A squash that builds a pending ADR.** When a job sees that its squash builds such an ADR, it sets the status
     line to `built in <change ID>` and writes the ADR's rules into the SPEC.
   - **Behaviour no ADR covers.** When a squash changes behaviour that no ADR covers, the job documents what landed
     and files one finding for the designer (`codeteam-land finding`, owner the orc zone, naming the designer).
     Nothing waits for it.
5. **The hold, per team: `[land] docs_hold`.** Creator sets it, as team setup.
   - `never` (the default): nothing waits for the docs.
   - `promote`: `codeteam promote` (§12) waits until the docs queue holds no job for a squash at or before the
     commit it would move `candidate` to. It then moves `candidate` to the commit that holds those docs commits. They
     change no product code, so the G9 pass it checked stands.
   - `publish`: `codeteam publish` (§12) waits the same way before it moves `main`.

   The hold only waits for the queue. It adds no review and no check.
6. **Code squashes no longer edit the SPEC files.** In a request folder, the zone guard refuses any write to a
   `SPEC*` or `INTERFACE*` file, with an error that names the docs seat. Only the docs seat and the designer may write
   a SPEC file. For the guard, the docs seat is the manifest assistant whose agent is `docs`; its `[seats]` name only
   addresses it (§24.3). The guard refuses the docs seat writes to `INTERFACE*` files, so no hand-written INTERFACE file comes back (step 2).
   This replaces the coordinator's docs pass for those files and the lane SPEC that rode with its code
   (§4 steps 6 and 7). A lead's hand-back no longer carries doc wording for them: the job reads the request order and
   the diff instead.
7. **A comment finding never sends work back,** at any gate: G2's change review, Kong's review (§7 step 3) and the
   reviews after a publish (§21 step 3). Comments are deprecated (Bob, 2026-12-11; the catalog's `comments` skill),
   and that skill says what happens to them.
8. **The docs review, a trial of the docs model: `[land] docs_review`.** Bob, 2026-12-11 (creator #31867): "the
   docs seat runs on GPT-6.1 Terra, reviewed by GPT-6.1 Sol until we are sure Terra does good work". It exists only as
   Bob's trial of the model, and it goes when he says Terra is proven. It is the one review a docs commit gets (step
   3), so it is no second check under principle 7. It holds nothing, so no work waits on it.
   - **The setting.** `[land] docs_review` is `true` or `false`, and `false` is the default. Creator turns it on for
     every team while the trial runs.
   - **What runs.** After each docs commit lands, the loop starts the docs-review agent on it, one review at a time.
     The agent's model is in its front matter: `gpt-6.1-sol` at medium effort. It reads the docs commit's diff, and
     the squashes and request orders the commit follows. Its report's last line is `GOOD` or `FIX`.
   - **A FIX report.** The report becomes the docs seat's next job, ahead of the queue. The job names the docs commit
     and the report. The loop hands it to the docs seat as `docs fix job <id>: commit <commit>; report <path>`.
     The commit that job makes is not reviewed again: the trial measures each docs commit once.
   - **Which commits the loop reviews: `<team root>/land/docs-landed.jsonl`** (land's docs-landed hotfix 559ca1dba;
     land #46783, Orc-Dan #46804; ADR 0207). The landing tool keeps one row per docs commit it publishes. Each row
     holds `id`, `time`, the `commit`, the `squash` (its change ID), the `kind` (`docs` or `fix`) and the `job` (the
     docs job's id, or `null`).
     - **Noting the job.** `docs-land` (step 3) notes, once the squash is approved and before the seat runs
       `docs-done`, the job `docs_next` gives at that moment, keyed by the squash's change ID. For a coalesced group
       that is its last job, and a fix job comes alone. The publish of that commit writes the row with the noted job
       and its kind. The row names the job the seat closed, whether the publish comes before or after `docs-done`. A
       failure to note is one stderr line, and `docs-land` still succeeds, since the approval is already saved.
     - **What the loop does with a row.** A `fix` row is the commit of a FIX job, which is not reviewed again. A
       `docs` row is reviewed once. A commit with no note gets `kind` `docs` and `job` `null`, so it is reviewed and
       never skipped.
   - **It never holds anything.** No landing, promote or publish waits for a review. `docs_hold` (step 5) does not
     wait for a FIX job.
   - **The count.** Each review adds one row to `<team root>/land/docs-review.jsonl`: the docs commit, the verdict
     (its last line) and the report's path. The landing tool prints each team's `GOOD` and `FIX` totals from that file,
     so creator can show Bob Terra's record.
9. **The interface diff, once `ccting interface` ships** (Bob, 2026-12-11, creator #32263; ADR 0144, accepted, not
   built). Ting generates each zone's public surface from the code (step 2). From then on, the landing tool runs
   Ting's interface diff for each squash, against the squash's parent.
   - **An empty diff:** the squash changed no name or signature another zone can use. The landing skips the zone's
     interface tests (the RITs of rule 11) and Kong's interface check for that squash.
   - **A diff that is not empty:** the landing passes the changed items to Jin, which picks the interface tests that
     reach them, and to the docs seat, whose job for that squash brings the SPEC's interface sections in line with them.

   Until `ccting interface` ships, the landing runs the zone's interface tests and Kong's interface check as it does
   today.
10. **Done when:**
   - a landed squash adds a job, and the docs seat's commit for it lands with no review and no G7;
   - two consecutive jobs on the same files make one commit;
   - a job that builds a pending ADR marks it built;
   - a request folder's write to a `SPEC*` file is refused;
   - no hand-written INTERFACE file is left in the repository, and each zone's interface promises are sections of its
     SPEC;
   - once `ccting interface` ships, a squash with an empty interface diff lands with no interface tests and no
     interface check from Kong, and a squash with a non-empty diff hands its changed items to Jin and the docs seat;
   - `docs_hold = "promote"` holds `codeteam promote` until the queue reaches the commit, and `never` holds nothing;
   - with `docs_review = true`, a landed docs commit gets one review and one row in `docs-review.jsonl`, a FIX report
     becomes the docs seat's next job, and the count prints each team's `GOOD` and `FIX` totals.

## 27. Every team has a Director

Bob, 2026-12-18 (creator #36193, required): "Directors for every team." He accepted the dan-2x pilot (Director-Dan2x,
running since 2026-12-17), and every team now gets a Director seat. The Director watches its team for Bob and changes
nothing itself. The designer owns the why and the design, and the orchestrator gets the work done (§16). The Director
checks that each does its own job. ADR 0167 records the calls made here, and ADR 0168 records the seat tabs.

1. **The seat.** A team's Director is the manifest's `[[assistants]]` entry whose agent is `director`. Creator adds
   that entry to each team's manifest, as team setup.
   - **Its name** is the entry's `name`, read through §24 step 3's one function. `[seats]` has no key for it, as on
     Dan 2.x (SPEC-dan-2x-herdr-core §12.1).
   - **Its model** is set in its entry, as for any seat. Our teams run it on `gpt-6.3-astra` at medium effort, as the
     pilot did.
   - **Its role** is the catalog's agent `director`, ported from the pilot's agent file. The team's name comes from
     the manifest, so the role holds no team's name.
   - **Its home** is the folder the entry's `home` names. When `codeteam2` starts a seat whose home is missing, it
     makes the home, with `ledger/` and `scratchpad/` in it. This holds for every seat. The pilot's home was made by
     hand.
2. **What it does.** This is the pilot's role, changed only where this section says so.
   - **It watches the orchestrator and the designer.** Each does its own job and not the other's, and the team works
     on its current milestone (§16).
   - **It counts what is delivered.** Only work on integration with the integration run green counts as delivered.
     A push, a landing request or a report of done does not.
   - **A stall** is one of these:
     - something stuck with no owner or no next step;
     - a `decision needed <team> <id>` fact still unanswered after the designer's next turn;
     - a seat doing the other's job;
     - work off the milestone.

     The Director sends one NOTE to the seat that owns the stall. If the stall is the same at its next check, it puts
     the stall to Bob with `codeteam-question`: the problem, two or more options, and its pick.
   - **The operator.** It forwards to creator any ask that needs creator's hands: a publish by hand into a shared
     origin, a tool install, clearing a queue, a Ting index or a landing state, or routing between teams.
   - **Its status line.** Every check ends with one line to Bob on the general room, even when nothing changed:
     `HH:MM <team>: milestone <name>; delivered <green since last check>; stuck <what, owner>; waiting on Bob <item or none>`.
     It files the same line as its MOOT fact `director status <team>`, replacing the last one.
   - **Its memory is MOOT.** It keeps three kinds of fact:
     - `director status <team>`;
     - `director watch <team> <id>`, one for each open stall;
     - `delivered <team> <milestone>`.

     It reads the team's milestone and decision facts and never changes them.
   - **Its reports** (Bob's Director report rule, via creator #54338; live hotfix ae9be9f66; ADR 0267). A report Bob
     or creator asks for is saved in MOOT first, and only there while MOOT works.
     - **In MOOT.** One memory (`moot_file_memory`) holds the full Markdown, kind prose, with a descriptive subject, at
       `directors/<team>/reports/<slug>`. The Director reads it back with `moot_memory_get` and sends the memory ID
       with its reply. When a write's result is uncertain, it looks the report up before it writes again, so no report
       is filed twice.
     - **The fallback.** Only when MOOT is down or the write fails does the Director save a new Markdown file in its
       own `ledger/reports`: `codeteam2 say <manifest> reports <Director> REPORT <YYYY-MM-DD-topic>.md '<report>'`.
       `codeteam say` takes the same REPORT form. It hands the report to that same writer before any other step,
       so both commands write the file the same way (runtime `say.py`; lrypynrz#7; ADR 0267 amendment 1).
       The command sends no mail. It writes only to `<team root>/design/<Director>/ledger/reports/` and only a new
       file, a plain basename ending `.md`. It refuses a link on the path, and it refuses any seat but the team's own
       Director. It reads the file back before it answers. The Director then sends the path with its reply.
     - **Everything else stays read-only.** Source, project files and every other file are not the Director's to
       write. This rule outranks the generic memory and handoff guidance in the seat's skills.
3. **What its tools allow.** Bob asked that the read-only limit be enforced by the seat's tools, not only by its role
   text.
   - **Allowed:**
     - reading files;
     - `codeteam2 status` on its team's manifest;
     - `codeteam2 say` to its team's orchestrator, its designer, Bob or creator;
     - `codeteam-question`;
     - MOOT reads, its journal, and filing and retiring facts;
     - filing a report memory (`moot_file_memory`) and the `codeteam2 say ... reports ... REPORT` fallback, as step 2's
       reports bullet says (ADR 0267). The guard permits the memory call only under
       `directors/<manifest product in lowercase>/reports/`, with no `..` path segment; a missing product or location
       is refused;
     - code-index reads (Ting), which change nothing;
     - its own task list (TaskList, TaskGet, TaskCreate, TaskUpdate). The list is the seat's working checklist and
       binds no one (charter, always-true 3), so writing it changes no team state. "Changes nothing" in this section
       means no team state (hooks 2efd1b17f; Kong via Orc-Dan #37673; ADR 0170).
   - **Refused, with an error:**
     - every other shell command;
     - editing or writing a file, except the report fallback;
     - a build, a test or a checkout;
     - starting an agent;
     - any other MOOT write: a memory other than a report, a link or an import;
     - mail to anyone else.
   - **Where the refusal lives.** The agent's tool list and the zone guard refuse these, not the role text. A step
     that seems to need more is a finding for Bob, never a workaround.
4. **Who tells it.** The orchestrator's role and the designer's role tell them to message their Director at once about
   three things: anything stuck, any decision for Bob, and anything that needs the operator.
5. **A timed wake.** Bob asked for the pilot's 30-minute check for stuck work as a timed wake on every team. The loop
   sends it, as on Dan 2.x (SPEC-dan-2x-herdr-core §12.2). That way a manifest needs no change when 2.x takes over.
   - **The setting.** An `[[assistants]]` entry may set `timed_wake_min`. The Director's entry sets 30.
   - **What the loop sends.** Every `timed_wake_min` minutes, the team's loop puts one REQUEST from `codeteam` in that
     seat's mail, on the seat's own channel: `Timed check (every <n> min): do your full check.` The seat's role says
     what its check is.
   - **How it is delivered.** From there it is mail like any other. It starts a staff seat that is absent, and it
     waits for a turn end.
   - **Never more than one waiting.** No timed wake is added while an earlier one to that seat is still undelivered.
     The seat's record keeps the time of the last one sent, so a restarted loop does not send one early.
   - **None while the team is halted or down, or while the seat is held.** A team is down while `team/down` exists
     (`lib/dan/scheduler/runtime_timed_wake.py`; Kong via Orc-Dan #37396; ADR 0170): a team that is down has no
     sessions to wake.
   - **Left out of team idle.** A seat with a timed wake does not count in `team_idle` (`lib/dan/patrol/team_idle.py`):
     neither its state nor its last work counts. Its timed turns would otherwise make a stuck team look busy.
   - **The launchd wakes in use until then.** Creator set up launchd jobs to wake the Directors: one for the pilot,
     and one per team while this change was built (Bob, 2026-12-18 11:1x, creator #36214). Each is named
     `com.codeteam.director-wake.<team>` and is part of creator's setup. Creator removes each team's job once that
     team runs on a Dan with the timed wake, so no Director is woken twice.
6. **Seat tabs** (Bob, 2026-12-22, creator #42261, for every team; it replaces his 12-18 tabs, creator #36271, and
   ADR 0168). A team's herdr workspace has one tab per group. A seat's group comes from its role or its agent, never
   from its seat name:

   | Tab | Seats |
   |---|---|
   | `Leads` | The Director (the `[[assistants]]` entry with agent `director`) and the designer (role `designer`). |
   | `Orc` | The orchestrator and the Backporter. |
   | `Staff` | Kong, Nagatha and Perkins: the reviewer, the lander and the security reviewer (§24 step 3). The docs and docs-review seats sit here too, since they review landed work beside Kong. A seat in no other group falls back here. |
   | `Team` | The loop's own pane (the `ccdan` loop once the rename cuts over). |
   | The lane's name | Each lane coordinator, one tab per lane, as today: each runs its own zone, and one tab of all of them would hide which lane needs a look (Designer-Dan #42266). |

   - **One rule gives a seat's tab.** It is today's `tab_of` (`lib/dan/scheduler/runtime_tab_of.py`), changed in
     place and never copied. Loop builds the groups as herdr-tab-groups (#42264) on the 1.1 line.
   - **When it applies.** A team's tabs follow the rule at its next `codeteam2 up` or loop restart. Where herdr can
     move a running session's pane, the pane moves without a restart. Where it cannot, the pane moves at the
     session's next start.
7. **Done when:**
   - a manifest `[[assistants]]` entry with agent `director` and a `home` renders the role and starts the seat, and
     the seat's home is made if it was missing;
   - the Director's tools refuse every shell command step 3 does not allow, a file edit, a build, a checkout, starting
     an agent, and mail to anyone but its orchestrator, its designer, Bob or creator;
   - the orchestrator's and the designer's roles name their Director and say when to message it;
   - the Director's role carries step 2's reports bullet through role rendering, a new seat and an upgrade. A real
     report is filed in MOOT and read back, and a real fallback file is written and read back, with the MOOT write
     made to fail (ADR 0267);
   - a seat with `timed_wake_min`:
     - gets one REQUEST per period;
     - never has two waiting;
     - gets none while the team is halted or the seat is held;
     - is not counted by `team_idle`;
   - `tab_of` puts each seat in the tab of step 6, and tests show each seat's tab.

## 28. Only a failing test or a failing build stops work

Bob, 2026-12-18 13:0x (house rule 3, creator #36310, required; METHOD-no-false-stops-2026-12-18): "Only a failing test
or a failing build may stop work." Anything else a tool hits is a tool fault. It takes a labelled slower path, and work
goes on. Where an earlier line of this spec says that a step refuses with a hard error or waits with no deadline, this
section governs. ADR 0169 records the calls made here.

1. **Two kinds of exit.** A Dan step ends in one of two ways:
   - a real stop: a failing test or a failing build;
   - a tool fault, named by a reason word.

   A caller never treats a tool fault as a stop. It takes the step's slower path, or it reports the fault while other
   work goes on. Missing evidence never counts as a pass.
2. **Dan's slower paths.**
   - **A pick the join cannot make runs wide** (§5 step 2). When ccting cannot answer for a file in the join's reach,
     the join runs every check of the request that ccjin reads as not `proven`, and labels the run a tool fault.
   - **Jin's refusals** take Jin's own slower paths: run wide, run fresh, use the fork point. Jin builds those. A Jin
     exit that is still neither a pass nor a fail is a tool fault. The request does not join, because missing evidence
     never counts as a pass, and the fault is logged (step 5).
   - **No upstream or no base.**
     - Every request branch has its zone as its upstream, and `wo-cut` sets it.
     - The join rebases the request onto the zone first, then proves it with `--base <zone tip>`. So a folder cut
       before a zone-wide fix proves with that fix.
   - **Rule findings warn and are counted; they never refuse.** At tool-check, a finding of any rule passes as a
     warning and is counted (§5 step 1). Bob named the rules about form, such as Tao's comment rules. A finding of a
     rule about code is neither a failing test nor a failing build, so it warns too.
   - **A test run by hand.** House rule 2 covers the case where Jin itself is the blocked tool. There, an orchestrator
     writes a hand-step record for one folder: the folder, the blocked tool, the reason, who wrote it, and an expiry a
     few hours ahead.
     - While the record is live, the zone guard lets the orchestrator and that folder's leads run tests directly.
     - The record lapses by itself, so no guard is left off.
     - Only an orchestrator may write it.
     - The run's output is evidence labelled `by hand` (§1 principle 8).
   - **A tool-check run by hand** (temporary; Bob, 2026-12-22 19:1x, via creator: "for the time it takes to finish
     these tools"; ADR 0171). When tool-check fails on a named tool fault, such as cctao's "report is not a JSON
     object" while `cctao check` run directly exits 0, the request's coordinator may record that direct run:
     `codeteam-land <manifest> tool-check --by-hand <cctao json> --fault <text>`.
     - The row it writes is labelled `by hand`, names the fault, keeps the hand run's output, and is for the
       request's last commit's tree, as a tool-check row is. The join accepts it as a passing tool-check (§5 step 1).
     - It is for a named tool fault only, and records only a passing direct run (exit 0). A direct run that fails is a
       failing build, which stops the request as any does. A call
       without the fault or the hand run's output is refused, exit 3, as `by-hand-g7`'s is (§11).
     - The fault is logged (step 5), so its owner fixes the tool. When the tools are finished, this bullet and the
       option go.
   - **A refused step is a tool fault** (Coord-land #41407, #42036; Coord-shared #42052; ADR 0171). A step whose
     record is `REFUSED` (zone-tool's result when the run printed its one `REFUSED:` line, the reason being that line)
     did not test the code. It is never a pass, and never a red:
     - the step does not pass, and prints its reason line as the cause;
     - it names no failed test, sends nothing back to a zone, files no finding against one, and starts no bisect;
     - it writes one fault line (step 5), and its NOTE goes to the refusal's owner: creator for team setup, the zone
       for its `zit_skip`, the tool's team for a tool refusal;
     - at landing, only the batch whose step was refused is held. Every other approved squash keeps landing, and none
       waits behind it. A `FAILED` step beside it sends back as any red does.
3. **Every wait and every run has a deadline.**
   - Each team sets its own deadlines in its manifest, and long builds set longer ones.
   - Past its deadline, a step takes its slower path or reports a tool fault.
   - Nothing waits inside a held queue slot.
   - This replaces SPEC-time-limits §1, and every "no deadline" in this spec, for the waits and runs of Dan's tools.
   - **Dan's defaults.** A team whose manifest sets no deadline gets these. They are Orc-Dan's values (#36328), adopted
     by the designer as Dan's defaults:

     | What | Deadline | Past it |
     |---|---|---|
     | A queue slot with no live child and no output | 20 min | The slot is dead: killed, and its job requeued at the front (step 6). |
     | A queue slot whose live child is silent | 20 min | Logged as the tool fault `silent-live-child`. The run goes on, and only its wall time ends it. |
     | A zut or zit prove | 90 min wall time | Killed and logged as a tool fault, never a stop. Its missing evidence counts as no pass. |
     | G7 (the rit prove) | 180 min wall time | The same. |
     | Every wait in Dan's tools: the queue's, and the lock waits of §4 step 1 and §11 | 30 min | Logged as a tool fault. The wait goes on, and a wait is never killed. |
     | One child of the mirror run (§25 step 3): a git push, a per-branch retry or the sweep | 20 min | Its process group is killed, and the run logs `mirror-overrun` and goes on to its next child. |
     | The whole mirror run | `mirror_min` (60 min) | The running child's process group is killed, the run logs `mirror-overrun` and ends, and it writes no success record. |
     | A required `ccwuji save-push` checkpoint (§32 step 3) | 10 min | Killed and logged as `save-push-timeout`; the step does not advance (§32 step 4). |
     | Each git call of the zone push (§5 step 6): the push, the replay push, the read-back | 10 min each (`ZONE_PUSH_DEADLINE_S`, 600 s; no manifest key yet) | Its process group is killed and it is logged as `zone-push-timeout`, owner creator. Nothing closes, the command exits 7, and the ZIT pass stands. |
     | A mail forward to another team (`codeteam2 say` run by the forwarder) | 15 s | Logged as `forward-timeout`. The message stays `queued`, and the loop retries it. |

   - **A delivered prompt with no turn.** When herdr continues to show a seat working and its delivered prompt has not started a turn by `blocked_alert_min`, the loop sends one NOTE to the orchestrator and one herdr notice for the episode. It does not type or redeliver the prompt, and the seat's mail waits. A compacting seat gets at least 600 seconds before the alert.
   - **Any other run,** such as G9's validation or a long build, gets its wall time from its team. Until it has one,
     the two silence rows cover it.
   - **The mail forward's key** (FIX-FORWARD yvvvxmuq#19; ADR 0237). A team sets the deadline in seconds as
     `[v2] forward_timeout_s`, default 15. The forwarder reads it each time it forwards; a value that is not a number
     refuses the forward with an error and stores nothing.
   - **A pass stands when the restore after it fails** (Orc-Dan #45525, creator #45481; ADR 0199).
     - A zone test run's pass is recorded as soon as its tests pass, for the commit they ran on.
     - The folder restore that follows waits on a held lock as any wait does, and any other refusal it meets is a named
       tool fault.
     - Neither takes the pass back. The pass is about the tested commit, not the folder's later state, and erasing it
       would rerun the zone's tests for a tool fault (principle 7).
4. **State a dead process left does not count.** A marker or a queue entry carries the pid of the process that wrote
   it. Every reader checks that pid, and clears an entry whose process is gone. The first such marker is G7's
   `g7_started`. This is for markers that stand for a running process. A lasting record that ends with its entry,
   accepted or refused, carries no pid (Orc-Dan #41246; ADR 0172).
   - **Stopped by a signal** (land #42785, Orc-Dan #42787; ADR 0172). A landing command that a SIGTERM or SIGHUP
     stops restores its trees and records before it exits, so the stop loses nothing. `join`, `zit`, `validate-run`,
     `promote`, `alpha-bisect`, `migrate`, `g7-run` and `land-verdict` print `land: stopped (<signal>); restoring
     the trees and records` and exit 128 plus the signal (143 for SIGTERM). `queue-run`'s hourly sweep stops at the
     signal past its per-step catches, removes the proof tree of a join it was running, and exits the same way, with
     no `kept` line. A step that dies on its own is not this: the sweep prints its `kept` line and goes on
     (`zone/docs/SPEC.md`).
5. **Every tool fault is logged.**
   - One shared log for all the code-chi tools takes one line per fault: the time, the tool, its version, the reason
     word, the folder and the minutes lost.
   - When the same reason appears twice in an hour, it goes to the owning team's orchestrator as a fast fix. The hour
     is a rolling 60-minute window keyed on the reason word; the owner comes from the team mapping (ADR 0279).
   - **One fault, one line.** A tool that writes its own line is not logged again by its caller. From Jin 2.1.1, Jin
     writes the lines for its own faults as `ccjin` and for Ting's as `ccting` (SPEC-jin 13.5; Orc-Jin through creator,
     2026-12-18 13:59). So no Dan caller writes a line for a ccjin exit, and the alert maps `ccjin` and `ccting` to
     their owning teams.
   - The shared `append_unless_logged` helper normally suppresses a matching entry from now back through 60 seconds
     ago, inclusive. A match has the same tool, version, reason and folder; a future-dated entry does not suppress
     the append. Callers can select another window, use `None` for no time limit, or exclude version from matching.
     The check and append use one bounded lock; on lock timeout they proceed without it on a best-effort basis.
   - A daily table is made from the log.
6. **The build queue.**
   - A slot with no live child and no output past its deadline is killed, and its job goes back to the front of the
     queue.
   - A job records the real path of its binary when it is submitted.
   - A call nested inside a job takes that job's slot.
   - Identical jobs waiting in the queue are merged, and abandoned jobs are reaped.
   - **Each team has a Jin lane** (Bob, 2026-12-20, jin-team-lanes, 505579f95; Orc-Dan #40789; ADR 0172). On 12-18
     class `land` held all 8 ccjin slots, and dev proves waited 2.7 h. Each team gets one reserved Jin slot, beside a
     shared pool for short proves (`pool_cutoff_min`, 5 by default; `jin_pool_slots`, 4 by default; both in
     `queue.toml`). A gated `ccjin prove` that is not `--full` takes its team's slot or the pool, by its estimated
     time and whether its last run overran; a full prove keeps the long lane. `ccjin_slots` stays the cap on all
     running ccjin jobs. The full rules are in `zone/docs/build-queue.md`. For these proves the lanes replace the
     team guarantee, the quick lane, the class pool and the dev share of ccjin slots, which go from this spec.
7. **Installing a tool version.**
   - A new build is installed beside the current one.
   - A two-minute smoke prove runs on a tiny fresh folder. Then the shared path switches over, on the Mac and on omega.
   - If the smoke prove fails after the switch, the shared path goes back to the previous build by itself.
   - Exactly one previous build is kept per tool, and the next install replaces it.
8. **Creator not active.** A request to creator with no answer in 10 minutes counts as creator not active. The
   orchestrator then publishes the fast fix itself, with `codeteam-land <manifest> hotfix` (§22 step 1), as house
   rule 1's decision A allows.
9. **The loop's disk alarm** (`lib/dan/policy/disk_alarm.py`; FIX-FORWARD yvvvxmuq#17; ADR 0237). It stops nothing
   and holds nothing, as this section requires. The tool measures, and no agent checks disk space (the rules file's
   disk rule).
   - **When it fires.** When the team root's free space falls under 100 GB (decimal: GiB × 2^30 / 1e9), the loop
     sends one `DISK LOW: <n> GB free for <root>, under 100 GB` alarm, to creator and to Bob only. Exactly 100 GB is
     not under.
   - **Once per crossing.** It fires once as free space falls through 100 GB. It re-arms only after free space has
     stayed at or over 100 GB for 2 hours, which outlasts a Time Machine snapshot's swing.
   - **An unreadable reading** keeps the last crossing state.
   - **Team disk budget as built.** At team open, `[disk] budget_gb` is read as a positive number; if absent the
     budget is `None`. A non-table `[disk]` or a budget that is not a positive number refuses the open with a
     manifest error. This setting is separate from the free-space alarm.
10. **The loop delivers the oldest mail first** (creator #55733; ADR 0276). No seat's mail waits behind another
    seat's, and no seat has priority, the orchestrator included.
    - **Transcript reads for lane state** (runtime ltvnyqrvtzykxppksxmmmumouowmmkys). A transcript reader keeps a per-instance least-recently-used cache of up to 256 paths. It reuses parsed records when the file's size and nanosecond modification time match, and rereads when either changes. Malformed JSON lines and JSON values other than objects are skipped. A stat error returns no records; unchanged size and modification time do not reveal a content change.
    - **The order.** The loop acts once per fresh observation of the team, so each tick's deliveries go in the order
      of each session's oldest waiting message, oldest first. That is the order lanes already wake in. A session's
      place comes from its mail's age, never from its place in the manifest.
    - **Why it matters.** Before this, deliveries went in manifest order. One delivery ends the tick's acting, so a
      seat listed early that has new mail at every tick was served at every tick, and lanes listed after it waited.
      Land and Shared waited over 30 minutes while the orchestrator was served first.
    - Every other delivery rule stands: mail goes only to a ready session, in one prompt, and held mail waits for
      its session to change.
11. **Done when:**
   - the join runs wide when ccting cannot answer, and labels and logs the fault;
   - a request branch has its zone as its upstream, and the join rebases the request before it proves with `--base`;
   - a rule finding passes tool-check as a warning, and is counted;
   - a live hand-step record lets that folder's tests run directly, and an expired record does not;
   - a coordinator's by-hand tool-check row for a named fault lets the join through, and a row without the fault or
     the hand run's output is refused;
   - a refused step holds only its own batch, sends nothing back and starts no bisect;
   - a reader clears a marker whose pid is dead;
   - with no deadline in the manifest, each row of step 3's defaults acts as the row says, and a manifest value
     replaces it;
   - a tool fault writes one line to the shared log, never two, and a reason seen twice in an hour reaches the owning
     orchestrator;
   - the queue kills a dead slot and puts its job back at the front, merges identical jobs, and gives a nested call
     its caller's slot;
   - with land holding its share of the ccjin slots, a dev job still starts, through the team guarantee and the quick
     lane too;
   - a tool install whose smoke prove fails goes back to the previous build;
   - the orchestrator can run `codeteam-land <manifest> hotfix` itself;
   - with two ready sessions holding mail, the one whose oldest message is older is delivered to first, whatever
     their order in the manifest.

## 29. Clean before new work

Bob, 2026-12-23 (creator #43321, top priority, on the 1.1 line and backported to main for the running teams): "Dan
must enforce removing build artifacts, and block new work until earlier landed work is clean. Every folder in this
project has a Makefile with "make clean" for exactly this. (1) When a request joins, lands or is retired, Dan runs
"make clean" in its folder (and in its workcrews copies), then removes the folder. (2) A gate: before Dan cuts a new
request, starts a lead, or lets a team land, it checks that the team's earlier landed, joined and retired requests are
clean, meaning no folder left and no build output (target, cargo-target, .build, DerivedData, node_modules,
__pycache__ and so on). If any isn't, Dan refuses with the list of dirty folders and the make clean command to fix
them. No override except an explicit "kept on purpose" ledger line, which patrol reports daily. (3) Zone folders run
make clean after each zit and G7 run. (4) Patrol reports disk use per team."

This is Bob's own stop, beside §28's: a dirty earlier folder stops new work until it is cleaned or kept on purpose.
ADR 0182 records the readings below.

1. **The clean command is `make zone-clean`.** It is Dan's target in `zone/zone.mk`, and every worktree of every team
   reads it through `MAKEFILES`. That is the "make clean" of Bob's order. `zone/zone.mk` also gives `make clean` as
   `make zone-clean`, for a repository with no `clean` of its own, and never overrides a repository's own `clean`
   (Bob, 2026-12-24, creator general.log:30959; ADR 0260).
   - It removes the build output named in one list, kept once in shared, at any depth: `target`, `cargo-target`,
     `.build`, `DerivedData`, `node_modules`, `__pycache__` and the rest of that list.
   - A folder with one of those names that holds a git-tracked file is source, not build output. `make zone-clean`
     keeps it, and step 3's check does not list it. Both read one predicate, kept once in shared beside the list
     (house design rule 1), so the gate never waits on a folder that the clean keeps (zonetool #43662, Orc-Dan
     #43871; ADR 0186).
   - **The build queue's disk sweep uses the same list and predicate** (buildq sweep-build-output and
     sweep-gitdir-keep, published c947c5139; ADR 0277). When the watchdog's disk floor is reached, it removes the
     build-output folders of an idle tree, each picked through `dan.paths.is_build_output`, never one that holds a
     git-tracked file. A tree whose `.git` entry exists (a file, a folder or a link) but whose checkout git cannot
     read keeps every build-output folder, since git cannot say what it tracks. Only a tree with no `.git` entry,
     which git does not know, is treated as tracking nothing.
   - It works only under its own resolved zone or request root. On any doubt it refuses before removing anything.
   - It prints the bytes it freed.
   - **Ting's index has its own target** (Bob, 2026-12-24, creator general.log:30947 and :30950, "KEEP TARGETS
     INDEPENDENT"; ADR 0260). `make tingclean` is a separate phony target in `zone/zone.mk`, used only when the
     repository has no recipe of its own. It closes the finished checkout's own index handles first. It then removes
     only that checkout's disposable Ting databases and search artifacts, keeping shared parents, configuration,
     active work and other checkouts' indexes. It is safe to repeat and safe when there is no index. `make clean`
     never calls it, and it never calls `make clean`: the clean leaves Ting intact, and `tingclean` leaves build
     output intact.
   - **At completion both run, the clean first** (the same order). When a request's work is finished, before its
     folder is removed (§5 step 6, §32 step 3), the clean runs, then `make tingclean`, each with its result recorded
     and a failure reported. Until land's completion step runs them, the lane runs both by hand in its own finished
     folder. That is the one clean a lane runs outside step 3's gate (SPEC-build-output-clean §1). The `tingclean`
     step goes once a recursive Ting removal is verified; the clean stays.
2. **On join, landing and retirement.** When a request joins, its change lands, or its work order is retired, Dan
   runs `make zone-clean` in its folder and in its `wo/<zone>/agent-*` copies, then removes the folder.
   - **A lead's agent copy** (`wo/<zone>/agent-<id>`) is cleaned and removed only when three things hold: no process
     has its working folder there, it has no unsaved files, and every commit in it is carried. Otherwise it is kept,
     and the step names it. No record links a copy to its request, so a kept copy does not hold the gate in step 3
     (land #43473; ADR 0183). Every path
   that removes a folder finds it by exact zone and request identity (`zone:wo`, or a name unique across the team).
   On any ambiguity it refuses before touching anything, naming the candidates (creator #43371).
3. **The gate.** Three steps first ask shared's dirty-folders check:
   - `wo-cut` and the landing (`land-change`);
   - a request lead's start, which hooks refuse.

   The check lists each of the team's landed, joined or retired requests whose folder is still on disk or holds
   build output. A folder with a kept-on-purpose line (step 4) is left out. While the list is not empty, the step
   refuses, naming each folder and the command that cleans it.
   - **Presence is the test** (shared #43749, Orc-Dan #43912; ADR 0188). Step 2 removes such a folder, so one still on
     disk is listed for being there, whatever it holds. The check looks for build output only directly under the
     folder and under its named package roots, so it stays inside the hook's time budget. `make zone-clean` is what
     removes build output at any depth (step 1).
   - **An unreadable record** is a tool fault (§28): it neither passes unseen nor stops work by itself. The check
     writes one fault line naming the record, and its NOTE goes to the record's owner: the zone a `wo/<zone>/<stem>`
     folder names, otherwise none, and then the NOTE goes to the orchestrator (ADR 0279). It then looks at the disk: a
     request folder there that no readable record accounts for is listed, with the reason `unreadable-record`, and is
     cleaned or kept as any other. When no such folder is on disk, nothing is listed for it.
4. **Kept on purpose.** The only override is one line per folder, in the ledger file of the seat that keeps it: the
   zone coordinator's `.ledger.md`, or the orchestrator's for zone `orc`. The line reads
   `kept: <folder path> <YYYY-MM-DD> <reason>`. Shared's check reads these lines. Removing the line ends the keep.
5. **Zone folders.** A zone folder runs `make zone-clean` after each ZIT run (Stage 3) and each G7. The loop also
   starts it after an idle lane exits, and halt runs it in eligible zone folders. Both set `ZONE_CLEAN_NO_WAIT=1` so
   they do not wait for a held zone ZIT lock. Halt reports a held lock as skipped and other nonzero exits as failures.
6. **Patrol.** Each day, patrol reports disk use per team and lists every kept-on-purpose line, with its date.

## 30. Dan's public names: ccdan

Bob, 2026-12-22 (creator #42073, #42074 and #42088; the multi-harness work order's "The name: ccdan"): the program
is `ccdan`, the fleet's `cc<tool>` form, as the charter's `ccdan init` and `ccdan up` already name it. Bob, via
creator #42088: no compatibility links, and no old environment name is read. ADR 0187 lists the readings below.

1. **Programs.** One program with subcommands. `bin/ccdan` only dispatches.
   - `codeteam` becomes `ccdan`, `codeteam-land` becomes `ccdan land`, `codeteam2` becomes `ccdan loop`, and each
     `codeteam-<x>` becomes `ccdan <x>`.
   - A name without `codeteam` in it keeps its name (`zone-tool`, `watch-agent`, `py-syntax-check`).
   - `ccdan init` is the team set-up. `ccdan up` is `ccdan loop`'s up, the one start path §25 and §27 name.
     `ccdan promote` is §12 step 1's promote. `ccdan publish` and `ccdan install` refuse, naming the missing verb,
     until they are built.
2. **The team.** The team and its manifest `codeteam-jj` become `ccdan`. The checkout defaults to
   `~/devlop/team-ccdan/design/ccdan` unless creator names another. Moving the manifest and the checkout is creator's.
3. **Environment.** Every `CODETEAM_<KEY>` becomes `CCDAN_<KEY>`. The rule is the prefix, so it covers every key,
   among them:
   - `SESSION`, `ZONE`, `HOME`, `WARM`, `WARMING`, `RIT_SELECTOR`, `MAIL_FORWARDED`;
   - `MANIFEST`, `INSTALL_ROOT`, `LAND`, `LAND_TOOL`, `CARGO_TARGET`, and the `HANG_*` keys.

   Code takes each name from `dan.paths.env_name`, never written out (house design rule 1).
4. **Names Dan writes into records.** From a team's switch on:
   - `made_by` and the `Made-By:` trailer name `ccdan land` (for example `Made-By: ccdan land doc-fix`);
   - the landing's git identity is `ccdan land <ccdan@local>`;
   - the mail sender and the herdr session are `ccdan`.

   They come from `dan.paths`' `NEW_STORED`.
5. **No old name is read, except in history.**
   - No program reads an old environment name, and no program answers to an old program name.
   - Records already stored cannot be rewritten: landing records, findings, ledgers and git authors in history. So
     a reader of them also matches the old values. Those values live once, as `OLD_STORED` in `dan.paths`, never as
     literals in a reader. That is reading data, not a link to an old program.
6. **What this section does not rename.** A name not in steps 1 to 4 keeps its name until a line of this spec names
   it. Examples are the launchd prefix `com.codeteam`, the on-disk markers, `git config codeteam.*`, `~/.codeteam/`,
   the hosts and outbox files, the `kinds:` line and the `[codeteam]` mail prefix.
7. **The cutover.**
   - The set `ccdan-names` lands whole, with no name changed. In the set, each member routes its own readers and
     writers through `env_name`. Until the flip, `env_name` returns the `CODETEAM_<KEY>` it is given, unchanged, and
     refuses an empty key. `env_prefix` already names `CCDAN_`. So the set lands on develop-1.x, and every name a
     running team sets or reads stays as it was.
   - The flip is one later change, in `env_name` alone: it maps `CODETEAM_<KEY>` to `CCDAN_<KEY>`. Every reader and
     its writer take their name from that one function, so they flip in the same commit and none reads a name its
     writer no longer writes.
   - The flip is cut only when no program writes a `CODETEAM_` name out. Each name still written out, shared's own
     among them (`lib/dan/paths/queue.py:10`, `queue_conf_path.py:9`, `team_name.py:12`), moves to `env_name` first,
     in conversion orders the orchestrator runs. Under the identity a move changes no behaviour, so it waits on
     nothing. A test sets or reads a key through `env_name`, never by its written-out name, so the flip changes only
     the expected values in shared's names table. The values in `OLD_STORED` are records, not names a program reads,
     and stay.
   - The flip ships in the version each team is woken on at its switch.
   - At each team's switch, creator renames the manifest's `[env]` keys, `HANG_*` overrides included, and moves the
     manifest and the checkout.
   - Each team is a clean cut: it is stopped, its agent files are updated, and it is woken on the new version, with
     moot carrying its memory. The order is the pilot, then aimodel, then the rest.

## 31. Which harness may run which model

Designer-Model for Bob, 2026-12-23, via creator #44145, from aimodel's staged policy (omega,
`~/scratch/aimodel-openai-ay3yigbq/harness_policy.py` and `check_routes.py`). It covers OpenAI models only in Claude
Code now, and in Codex when Dan supports it. Neon and Helium run only in agy, never through Claude Code, Codex, a
plugin, a proxy or a direct API. If agy is unavailable, that assignment stops and is reported, with no substitution.
The rules hold after every model setting is resolved, overrides, switches, helpers, retries and fallbacks included.
Bob, 2026-12-22 (creator #42055): Claude Code stays the default path, so running teams are not broken mid-build. ADR
0190 records this section.

1. **The selection is resolved once, after every override.** The model and harness an assignment runs on are
   worked out from all of these together:
   - the seat's or agent's own setting;
   - the team manifest;
   - a blanket override such as `CLAUDE_CODE_SUBAGENT_MODEL`;
   - an implicit model, such as the docs seat's;
   - a model switch made inside a session (`/model`);
   - a retry;
   - a fallback.

   Then the routing rules are checked on that final selection, never on a setting before an override replaces it.
2. **The routing rules.** Each model family names the harnesses that may run it:
   - OpenAI models: Claude Code, and Codex once Dan drives Codex;
   - Neon and Helium: agy only. A Neon assignment may delegate only to Neon or Helium, and only inside agy;
   - any other model: the harnesses its team's manifest allows, with Claude Code as the default.

   The rules are data, kept once in shared beside the resolver. A team's manifest may narrow them for its seats, and
   may never widen them.
3. **No substitution.** When the harness a selection needs is unavailable, or the selection breaks a rule, that
   assignment does not start. The step writes one §28 fault line naming the seat or agent, the model, the harness and
   the rule, and sends one NOTE to the team's orchestrator. It never starts another model or harness in its place, and
   any fallback the multi-harness work adds picks only among selections the rules allow. Every other assignment goes
   on.
   - **A hook's refusal is reported by its caller** (ADR 0190 amendment 1). A hook holds no mail port, so it sends no
     NOTE. It writes the fault line and refuses the call with exit 2 and the rule's text. The calling agent then
     reports it: a session with one NOTE to its orchestrator, a subagent in its hand-back. A repeat of the same rule
     reaches the orchestrator through §28 step 5's alert. The loop and runtime, which have mail, send the NOTE as
     above.
4. **One resolver, called at every point that chooses.** A function in shared takes every setting listed in step 1
   and returns the final selection, or the rule it breaks (house design rule 1). Each point that starts or changes a
   model calls it, and none decides on its own:
   - **runtime's role rendering:** a seat's model, the implicit docs-seat model included;
   - **hooks' agent-effort guard:** a subagent's model, the blanket `CLAUDE_CODE_SUBAGENT_MODEL` override included,
     and a helper's (ADR 0190 amendment 1). These are new calls: the guard had no resolution of its own to replace.
     - The call's harness is the one the hook event comes from: Claude Code's `Agent` tool, Codex's `spawn_agent`.
     - `available` is that harness alone. A subagent runs inside its caller's harness, and a helper on another
       harness is a peer seat (step 8), so a selection that needs another harness breaks the rule here.
     - `narrow` is empty, so the resolver's default applies, until shared reads the manifest's narrowing. Then every
       caller takes it from that one reader.
     - On a `BrokenRule`, the guard refuses the call with exit 2 and the rule's text. It writes one line to the shared
       fault log through `dan.failures.append_fault` at `dan.paths.fault_log_path` (§28 step 5), as tool `hooks` with
       the rule's reason word, and it names the agent, the model and the harness. It writes no second line to its own
       `hook-events.log`, since one fault takes one line.
   - **loop's launch:** a seat's start and resume, a retry, a harness switch after a quota stall, and any fallback;
   - **a switch inside a running session**, where the harness reports it to a hook, through hooks. Where it does not,
     the lane's preflight names that as a coverage gap.
5. **Coverage.** The orchestrator orders the resolver and its callers. Each lane's preflight checks its points against
   aimodel's staged `harness_policy.py` and `check_routes.py` and reports each point not covered. Nothing is
   activated and no team restarts for this section; each team takes it at its switch to the 1.1 line.
6. **A harness per seat** (Bob's multi-harness work order, 2026-12-22, creator #42044; ADR 0192). Dan runs seats on
   Codex, agy and Grok Build as well as Claude Code. Each seat in the manifest names its harness. A seat that names
   none runs on Claude Code. The resolver (step 4) refuses a model in a harness the rules do not allow it in, with
   the rule as the reason.
7. **A fallback is a harness switch.** When a seat's harness cannot go on, for example on a quota stall, the fallback
   moves the seat to another harness. It keeps the seat's model wherever step 2 allows that model there. Where no
   allowed harness is left, step 3 holds: the assignment stops and is reported, and no other model takes its place.
8. **A cross-vendor helper is a peer seat.** A helper on another vendor's model is never run inside the calling
   seat's harness as a subagent. It runs as a seat of its own, in its own harness, and the two talk through Dan's
   mail like any two seats.
9. **Grok Build's skills and commands** are approved. On Grok Build, Dan places its skills and commands in Grok's own
   form, from the same one source as every harness's agent files.
10. **The order** (creator #42044). A Codex-only team first, then an agy-only team (Neon and Helium), then a Grok-only
    team, then a two-hour demo, then messaging across harnesses, then aimodel. Each harness gets one ADR covering the
    work order's eleven items, checked against that harness's command-line tool on the machine: launch and resume,
    agent files, hooks, rules and skills, the limits where a harness has no hooks, MCP, panes and mail, leads and
    helpers, quota stalls, transcripts and cost, and install and trust.

## 32. Request checkpoints go to the remote: `ccwuji save-push`

Bob, 2026-12-23 (creator #45018, #45020 and his approval at 12:53; ADR 0196). Dan saves each request at defined
points in its life with one explicit verb. The verb saves locally, pushes the request branch to the configured remote
and checks it there. "Handle failure explicitly without advancing a required checkpoint." Agents use the same verb
for their own extra checkpoints. Bare `ccwuji save` stays local. There is no timed mirror, no second Dan push and no
separate review of the push.

1. **The verb is Wuji's, and its contract is the pin** (creator #45171: Wuji's orchestrator and designer and Dan all
   on Wuji commit `7b222596d`, which replaces `b7ce6faa9`; ADR 0128 there). No interface change is made without joint
   agreement. The call is `ccwuji save-push ["<sentence>"] [--path <p>]... --json`, run in a request folder with the
   actor as for `save`. It works on request branches only.
   - **With a sentence,** it saves as `save` does, then pushes.
   - **Without one,** it saves nothing, pushes the saved tip and lists the unsaved paths.
   - **The push.** The request branch goes to Wuji's checkpoint remote as an ordinary branch. The push is leased,
     never a bare force:
     - a rewrite Wuji made itself, such as a join's rebase, replaces the earlier checkpoint under the lease;
     - a remote commit Wuji did not put there is a divergence, and it is never overwritten.
   - **Exits and outcomes:**
     - 0: `pushed` or `already-pushed`, and the read-back holds the saved commit;
     - 2: `no-remote`;
     - 3: `remote-diverged` or `push-refused`;
     - 5: `remote-unreachable`, `push-failed` or `check-mismatch`.

     The local work is kept in every case.
   - **A retry is the same command again.** Run again with nothing changed, it makes no commit and pushes the same
     commit.
   - **The JSON fields Dan reads** are flat: `saved`, `commit`, `remote`, `ref`, `remote_commit`, `unsaved`, `kept`
     and `reason`.
   - **Dan's fault line** is `save-push-<outcome>`. A checkpoint past its deadline is Dan's own `save-push-timeout`
     (§28 step 3), not a Wuji outcome.
2. **The remote.**
   - The checkpoint remote is the remote that `heads_remote` names (§25 step 3; unset, it is `origin`), through the
     same one reader. It is the remote the request resume and the branch sweep already read.
   - Dan sets it with `ccwuji init --checkpoint-remote <name>`. That is separate from the remote Wuji publishes to,
     which Dan never changes for this.
   - Ordinary branches go there on public repositories too (Bob).
   - **One remote for every request in Dan 1.x** (Bob, via Director-Dan #45762). A request whose work carries an
     open security finding pushes to the same checkpoint remote. Sending such work to a private remote is Dan 2.x
     scope only, and Dan 1.x does not support it.
   - **The checkpoint remote is on another machine** (creator #45112).
     - A local path or a `file://` URL is not one.
     - Creator checks the real setting on each host before switching a team, and tests read it from the per-host
       setting, never from `origin` alone.
     - Dan refuses the switch (step 7) on a host whose checkpoint remote is local, with one fault line naming it.
     - **A remote name the repository does not have is not one either** (creator #55733; ADR 0276). It is refused
       the same way, with one fault line naming it, and no `save-push` is called. This is the same sort §5 step 6
       makes for the zone push: a configured remote, then a URL, then a local path, then a missing remote.
   - On a team with `local_only = true` or `heads_remote = "none"`, Dan makes no checkpoint pushes, and its steps go
     on as before.
3. **Dan's required checkpoints.**
   - **How Dan calls it.** Dan calls the verb itself, through its one Wuji port (`save_push`, beside `save`), under a
     deadline (§28 step 3).
   - **It never makes a commit.** Dan calls the verb with no sentence, and only on a folder that join's own test of
     uncommitted work (records excepted, as join's are) finds clean. The push carries the saved tip.
   - **One push per commit.** Dan records the commit each checkpoint checked on the request's record. A checkpoint
     whose folder tip is that recorded commit pushes nothing, and its earlier check stands (§1 principle 7).

   There are three points, and no others:
   1. **tool-check, first,** before it judges the request. Unsaved work is refused there as join refuses it
      ("commit them (ccwuji save) first"). This is the lead's hand-back, so the work the change reviewer and Kong read
      is off the machine while it waits for them.
   2. **join,** after its refusal of uncommitted work and before it takes any ZIT lock, so a push never holds a zone
      lock. A join that rebases and stops (`moved`) leaves the rewritten tip to the next tool-check or join, whose
      checkpoint pushes it. A tip that a carried tool-check (§5 step 1) let through is pushed at the join that carries
      it.
   3. **Removing a folder that holds work its zone lacks,** before the folder goes:
      - `folder-remove`;
      - a given-up drop (`--drop`);
      - the ended-folder retire (§5 step 5).

      A folder whose every commit is on its zone needs no push.

      A removal never discards unsaved work (creator #45112). A folder with unsaved paths is kept, and the
      paths are named, since no checkpoint can carry them. This holds under `--force` too, since a diff alone does
      not carry the work (creator, 2026-12-23 20:37, on land's save-push-followups).

      **A folder whose git dir is gone** (a dead gitfile; Coord-land #52402, Orc-Dan #52404; ADR 0258). Git cannot
      say what such a folder holds unsaved, and its review findings went with its git dir.
      - The removal compares each file in the folder with the request's branch tip (`req/<zone>/<name>`) or its
        `refs/wuji/dropped/` tip. Generated cache, `.jin` and `.ccting` are left out of the comparison.
      - When every file matches a tip, the folder goes after the live-reader refusal. Its retired record says
        `findings unreadable: git dir <path> missing` and copies the request's carried FAIL rows and security-held
        rows. Nothing more is lost, since the findings were already gone.
      - A file that differs or is missing from the tip, or a folder with no tip to compare, is unique work. The folder
        is kept, with the paths named and one fault line owned by the zone's coordinator.
      - Dan writes no commit to save such files, since history is Wuji's.

   **Not checkpoints, and why:**
   - **The cut.** A new folder holds no work. Its branch reaches the remote at its first checkpoint, and an
     unreachable remote is found there.
   - **Inside join, after its rebase.** That runs under the ZIT locks, where a slow remote would hold the zone.
   - **Saving at join in place of the refusal.** A commit made there was never judged by tool-check, so the join
     would refuse it anyway.
   - **Before the squash.** Every request the squash carries already passed its join's checkpoint, so a second one
     guards against nothing (§1 principle 7). The zone branch is pushed when its ZITs pass (§5 step 6), never at the
     squash.
   - **Each lead unit commit.** That is step 5.
   - **A joined request's work.** From the join it lives on its zone, which reaches the remote at its next passing ZIT
     run (§5 step 6).
4. **When a required checkpoint fails, the step does not advance and keeps everything.** This is Bob's exception to
   §28 step 1: a required checkpoint that is not pushed and checked holds its step, and every other step goes on.
   - tool-check writes no row.
   - join neither rebases nor joins, and keeps the folder.
   - A removal keeps the folder.
   - The step prints Wuji's outcome word and report, and exits with its own "not pushed" code, which land names in
     `zone/docs/SPEC.md`.
   - It writes one fault line, `save-push-<outcome>` (§28 step 5).
   - To retry, run the step again. Dan does not loop on it.
   - **A held lock is waited on inside the deadline** (creator #55733; ADR 0276). When Wuji's folders lock is held,
     the checkpoint waits for it only within its own 10 minutes (§28 step 3), never in a retry loop of Dan's. Past
     that, the step reports `save-push-timeout` and holds, as above.
   - **No failure is silent.** Every outcome other than `pushed` or `already-pushed` is printed and logged, at a
     required checkpoint and at an agent's own (step 5). Nothing removes a folder or closes a request on a push
     that was not read back (§5 step 6).
5. **The agents' own checkpoints, on a switched team only** (step 7; runtime #45264).
   - There, role text tells leads to use `ccwuji save-push "<sentence>"` before they hand back, and for any unit commit
     worth keeping off the machine.
   - A failed one stops nothing. The commit is kept locally, the lead names the outcome in its hand-back, and
     tool-check's checkpoint pushes it again.
   - On a team that is not switched, the role text names no `save-push` and keeps plain `ccwuji save`, as before.
     Runtime renders the text from the switch reader of step 7.
   - The zone guard lets agents run `save-push` wherever it lets them run `save`. A ccwuji without the verb
     refuses it itself, as a usage error.
   - The verb works on request branches only, so a coordinator uses it only in a request folder, never in its zone
     folder.
6. **The remote branch's end is Wuji's tidy-up** (Bob, via Director-Dan #45794 and #45804).
   - **Wuji owns it.** Wuji tracks the pushes it made, checks whether each deletion is safe, and returns success, or
     danger with warnings about checkpoints building up.
   - **Dan never deletes a remote checkpoint itself.** It deletes no remote branch and no `refs/backup` copy, and
     land builds no delete. Dan only starts the tidy-up mechanically and shows the result.
   - **A direct call.** Dan is built on Wuji and assumes every Code Chi tool is present. So the tidy-up is a direct call
     through Dan's one Wuji port (`tidy_up`, beside `save_push`). It is not an optional integration, and Dan has no
     fallback of its own.
   - **When.** After each publish, which is when requests' checkpoints become landed work.
   - **Two kinds of result, never confused:**
     - **The call failed.** Wuji did not run, did not finish within its deadline (§28 step 3), exited with a code
       outside its contract, or gave output Dan cannot read. That is one fault line, `tidy-up-failed`, naming the
       cause. The next publish calls again.
     - **Wuji answered danger.** That is Wuji's verdict, not a failure of Dan's call. Dan writes one fault line,
       `tidy-up-danger`, carrying Wuji's warnings as given, and shows them on patrol. It never retries with any
       option that overrides Wuji's check.
     - Wuji's warnings about checkpoints building up are shown with either success or danger.
   - **The contract is joint.** Designer-Wuji and Designer-Dan agree the verb, its arguments, its JSON fields and
     its exit codes directly (creator #45821), and pin them as step 1's contract is. Dan does no discovery of the
     verb.
   - **Safeguards proposed for that review** (creator #45821): Wuji deletes a checkpoint branch only when its
     landing is verified, when it is at least seven days old, and when its tip is unchanged since Wuji last pushed
     it. These are proposals, not an approval to delete.
   - Until the contract is pinned and proven against an isolated bare remote (step 8), Dan makes no tidy-up call. No
     team cleans its remote branches live before then. Bare `ccwuji save` stays local.
7. **The switch, and the mirror's end.**
   - **The switch.** A team is switched when its manifest's `[v2] save_push = true`. Creator sets it, as team setup.
     - Unset or false, the team is not switched: Dan's checkpoints push nothing, and the ADR 0195 mirror job runs.
     - Shared's runtime-settings reader is its one reader. The loop, land and runtime read it there (house rule 1),
       and `heads_remote` and `local_only` do not stand in for it.
     - The reader answers whether the team is switched in effect: true only when `save_push = true` and the team has
       a checkpoint remote, which rules out `local_only = true` and `heads_remote = "none"` (step 2). So no caller
       checks those keys again.
     - **It also rules out a checkpoint remote that is not on another machine** (step 2; creator #55733, shared
       FIX-FORWARD vmnkkuot#201; ADR 0276). A local path, a `file://` URL or a remote name the repository lacks
       answers not switched, with step 2's one fault line. So land, the loop and runtime give the same answer for
       the same host: runtime renders no `save-push` text for a team whose required checkpoints push nothing.
     - **`save_push = true` with no checkpoint remote is not switched** (runtime #49978, Orc-Dan #49987; ADR 0239).
       A team such as forge, with `heads_remote = "none"`, pushes nothing, so it is treated as unswitched: the loop
       sweeps its request branches, the cron branch sweep stays off, and the ADR 0195 mirror job runs.
   - **On a switched team, the timed mirror stops.** There is no hourly job and no new `refs/backup`, and the loop
     writes one line saying so. Backups already written stay readable for restore.
   - **The local sweep moves to the cron sweep.** `branches_swept_by_loop` answers false on a switched team, so the
     cron sweep deletes its local landed branches. It deletes nothing remote: a remote branch's end is step 6's.
8. **Rollout.** There is none until both paths are proven against an isolated bare remote, through make with Jin off
   (Bob). The two paths are Dan's required checkpoints and an agent's own call. The proof covers success, push
   failure, check failure and retry. Then creator switches teams, as team setup.
   - **Proven means with the real `ccwuji`** (creator #55733; ADR 0276). A row run against a stand-in proves Dan's
     side of the contract only. No seat reports a checkpoint path verified until it has run against the installed
     `ccwuji` and an isolated bare remote, including the missing-remote case of step 2.
9. **Done when:**
   - each of the three checkpoints pushes and checks the request's tip, and pushes nothing when the tip is the one
     already recorded;
   - a push failure and a check failure at each checkpoint leave the step where it was, with the folder, its work
     and no new record, and one fault line;
   - running the step again after the remote is fixed passes;
   - a join's rebase followed by its checkpoint replaces the remote branch, and a remote commit Wuji did not write is
     refused as diverged;
   - an agent's `save-push` with a sentence passes the zone guard, and its failure stops nothing;
   - removing a folder with unsaved paths keeps it and names them;
   - with `[v2] save_push = true`, the team runs no hourly mirror and writes no `refs/backup`, and its local landed
     branches are swept by cron with nothing remote deleted; with it unset, the ADR 0195 job runs;
   - a host whose checkpoint remote is a local path, a `file://` URL or a remote name the repository lacks refuses
     the switch with one fault line, and every reader answers it not switched;
   - once step 6's contract is pinned: after a publish, Dan calls the tidy-up once, deletes nothing itself, and tells
     a failed call (`tidy-up-failed`) from a danger result (`tidy-up-danger`, with Wuji's warnings).

## 33. Codex seats

Bob's multi-harness work order (creator #42044), §31 steps 6 to 10. Checked against codex-cli 0.179.0 on this Mac,
2026-12-23. ADR 0197 records this section. A seat runs on Codex when its manifest entry names `harness = "codex"`
(§31 step 6). This section changes nothing for a Claude Code seat.

1. **Launch and resume.** Loop starts the seat in its pane with the Codex binary at the path the install record holds
   (step 11), never through a shell alias or wrapper such as `codex-home`:
   `codex -C <seat folder> -p <seat profile> -m <model> -s danger-full-access -a never`
   - **Prepared before the pane** (loop's launcher, 68e81fbb6; ADR 0292). Before it creates the pane, loop prepares
     the seat profile from the installed binary, the selected model, the role text, the team root and the installed
     hooks. A refused profile or an unreadable install record writes a seat fault and leaves the seat stopped. The
     launch script runs the Codex argv directly. A recorded Codex thread is resumed; with none, the launch is fresh.
     A Claude transcript id never chooses a Codex thread.
   - `-m` carries the resolver's selection (§31 step 4). The profile sets no model of its own.
   - **The profile is checked before the launch.** aimodel's staged launch check refuses `-p` because it could carry
     an unchecked model or provider. Designer-Aimodel agreed to named Codex profiles on the conditions below
     (creator #45576), and Dan meets them. The routing rules themselves (§31 step 2) do not change.
     - **An allowlist bound to the seat.** A seat profile may hold exactly two things:
       - the top-level key `developer_instructions`, holding the seat's text;
       - the one table `[plugins."ccdan@dan-<team>"]`, naming this team, holding only `enabled = true`.

       The launch check refuses anything else: any other key, any other table or nested table, another plugin, and
       another key inside that plugin table.
     - **Routing comes only from the host's policy** (Designer-Aimodel via creator #45604 and #45615). The profile
       layers on `$CODEX_HOME/config.toml`, so that file is checked too. A Codex team has a `CODEX_HOME` of its own
       (step 11), because the user's own `~/.codex/config.toml` sets routing keys, as it does on this Mac.
       - **The policy file.** Each host has one Codex launch policy, `~/.codeteam/codex-launch-policy.toml`. Creator
         writes it and seats can only read it. It pins:
         - the provider's name;
         - its endpoint (`base_url`);
         - its wire API;
         - the names of the environment variables that hold its auth and protected headers (`env_key`,
           `env_http_headers`). The secrets themselves are never in the file.

         On deltallm that provider is `cliproxy_lan`.
         - **Its shape** (ADR 0292). The policy file has the team `config.toml`'s own shape: `model_provider`, plus
           the one `[model_providers.<name>]` table. So the launch check compares the two key by key. In that table
           `env_key` may be left out, for a provider that authenticates by headers alone (`env_http_headers`), and
           `requires_openai_auth` may appear only as `false`. Any other key is refused.
       - **The team's `config.toml`.** It holds exactly the policy's provider: `model_provider`, plus the one
         `[model_providers.<name>]` table with the pinned values. It holds no other routing key: no `model`, no
         `profile` or `profiles`, no `oss_provider`, no second provider.
       - **The launch check.** It refuses when the policy file is missing, when the team's `config.toml` differs from
         it in any routing key, or when a variable it names is unset. Loop's launcher is the one trusted channel
         that reads the policy and starts a seat.
       - **Never a direct login.** A missing, conflicting or unreachable proxy stops the assignment, and §31 step 3
         applies. Dan never falls back to a direct login or to another provider.
       - **Live seats.** No live seat's login or provider changes under this step.
     - **One snapshot, launched as checked.** Runtime writes the profile, and the launch check validates those bytes.
       The launch then names that same file, `dan-<team>-<seat>-<hash>.config.toml`, where `<hash>` is the hash of
       the checked bytes, written once and made read-only. The check reads the hash again just before it starts
       the seat, and a file that no longer matches is refused. No second lookup can swap the profile.
     - **Codex's own state stays out of the profile** (runtime #45631, loop's capture D6). Under `-p`, Codex writes
       hook trust (`[hooks.state."ccdan@dan-<team>:…"]`) and `[tui]` state into the profile.
       - Dan keeps both in the team's `config.toml`. Setup copies the trust tables there from its one approval run
         (step 11).
       - **What else the team's `config.toml` may hold** (shared #46832; ADR 0197 amendment 7). Besides the
         policy's provider, the check allows exactly these, each of which another step writes, and refuses
         anything else:
         - the hook trust tables, for this team's plugin only (above);
         - `[tui]`;
         - `[projects."<path>"]` tables holding only `trust_level = "trusted"`, for a path inside the team root
           (step 11's project trust);
         - `check_for_update_on_startup = false` (step 11);
         - the one table `[plugins."ccdan@dan-<team>"]`, naming this team, holding only `enabled = false` (step 4:
           disabled here, enabled in each seat profile);
         - `[mcp_servers.<name>]` tables (step 6). The check does not judge their contents, since none of them is a
           routing key;
         - the one table `[marketplaces.dan-<team>]`, for this team's own local marketplace only (step 4; ADR 0292);
         - `[features.multi_agent_v2]` with `enabled`, and `[agents]` with `max_depth` (step 8; ADR 0292).

         Another marketplace, another key in these tables, and a routing key nested anywhere are refused.
       - **Codex honours it** (loop's follow-up capture, 31603c7c3). With the trust tables and `[tui]` in
         `config.toml` and only Dan's two entries in the profile, a `-p` seat shows no trust prompt, its hooks fire,
         and Codex writes nothing to the profile.
       - **A trust prompt replaces the profile.** When trust is missing or stale, as after a Dan release changes the
         hooks, Codex prompts. Answering it writes a new 0600 profile holding the trust tables and renames it over
         the old one, read-only or not, with no error. So the file's mode protects nothing. The hash check before
         launch is the guard, and it refuses a profile that was replaced.
       - **Trust is kept current before launch.** The setup step that approves the plugin's hooks (step 11) records
         the sha256 of the installed plugin's hooks file in the same run that copies the trust into `config.toml`.
         The hash lives in the team's install record, as `hooks_sha256` under `[codex]` in `install.toml`, never in
         `config.toml`, whose allowlist above stays closed. The launch check hashes the installed hooks file again,
         and a mismatch, or a record with no hash, refuses the launch with one §28 fault line, `codex-trust-stale`,
         naming the approval step. A seat never starts into a trust prompt. The runtime trust-copy function takes the
         approval profile's bytes, copies only this team's plugin trust tables and, when present, `[tui]`, and hashes
         `hooks/hooks.json` from the highest numeric installed plugin version. It refuses a team config with another
         key under `[hooks]`, or a replacement that would change other settings. The hash writer creates the install
         record and its parent if needed and preserves the record's other parsed keys. These functions implement the
         copy and record operations; their existence does not mean the installer or approval workflow is wired.
       - **A prompt in a seat's pane anyway** is never answered by loop. Loop writes one fault line, `codex-trust-prompt`,
         and the seat waits for the approval step.
     - **One explicit model.** The argv carries `-m` exactly once, with the resolver's approved model, and no `-c`,
       `--config`, `--oss` or `--local-provider`. A crew agent's model is routed under its parent seat's harness
       (§31 step 2's parent and child routing), through the effort guard (step 3).
     - **Refusal tests.** Shared's port carries a test for each way through:
       - a routing key in the profile;
       - a routing key inherited from `config.toml`;
       - an unknown or nested key;
       - a second `-m` or any `-c` override;
       - a profile changed after it was checked;
       - a different profile named at launch;
       - and the clean launch passing.
   - The sandbox and approval flags give the seat the reach a Claude Code seat has. The zone guard's hooks (step 3)
     are its walls, as they are on Claude Code.
   - Resume is `codex resume <thread id>` with the same flags, where the thread id is the one the seat's SessionStart
     hook recorded (step 3). Never `--last`: the most recent session in a folder is not always this seat's.
   - **Embedded, not the shared server** (capture D1, D11). With `-p`, Codex runs the seat embedded, without its
     shared background server. Mail still reaches the thread (step 7). This also keeps the seat on the binary the
     install record names. The shared server can download a newer Codex on its own: in the capture it ran 0.180.0
     while the CLI was 0.179.0.
2. **Agent files.** Runtime renders each seat's role and each crew agent in Codex's form, from the one source that
   renders the Claude Code files (§24):
   - The seat's role and the rules every seat loads go in the seat's profile,
     `$CODEX_HOME/dan-<team>-<seat>-<hash>.config.toml` (step 1), as `developer_instructions`. They never go in `model_instructions_file`, which replaces Codex's own base
     instructions.
   - Each crew agent (lead, coders, reviewers, runner) is a Codex custom agent: a TOML file holding its instructions
     and its model, in the team's `$CODEX_HOME/agents/`. The capture showed that a plugin's `agents/` folder is
     copied but never loaded, with no warning (D4). Setup places the generated files there from `team/codex/agents/`.
   - The agent catalog's generator renders the crew agents' TOML, as it renders the Claude Code agent files today.
     That generator is creator's. Runtime renders the seat profile.
   - The repository's own `AGENTS.md` belongs to the product. Dan never writes it.
3. **Hooks.** Codex 0.179.0 fires every event Dan's Claude Code hooks use: SessionStart, SessionEnd,
   UserPromptSubmit, PreToolUse, PostToolUse, PermissionRequest, PreCompact, PostCompact, SubagentStart, SubagentStop
   and Stop. Hooks maps each Dan hook to the same event and ships them in Dan's Codex plugin (step 4), never in a
   folder's `.codex/hooks.json`.
   - **Why the plugin.** Codex trusts a hook by its file's path (`[hooks.state."<path>:<event>:…"]` in its
     `config.toml`), so a hooks file inside each request folder would need trust again in every new folder. A
     plugin's hooks are trusted under the plugin's name (`[hooks.state."mootx01@mootx01:…"]` on this Mac), once per
     plugin content.
   - SessionStart records the seat's thread id for resume and mail. A hook receives it as `session_id` in its input
     (capture D8). The record is step 7's thread record.
   - **The map** (tptsnkur#107; ADR 0244). One file, `share/claude-hooks/codex-map.json`, states which Dan hook runs
     on which Codex event, and the plugin's hooks follow it. Its keys:
     - `codex`: the Codex version the map was captured on (`0.179.0`);
     - `entry`: the one entry script, `share/claude-hooks/codex-hook.py`;
     - `entries`: one object per mapped hook, `{hook, args, event, matcher, timeout}`. These are the Dan hook's
       file name, its arguments, the Codex event, a regex on the tool name (or null for every tool), and the timeout
       in seconds;
     - `not_mapped`: one object per Dan hook with no Codex entry, `{hook, why}`.
   - **How a mapped hook is called** (tptsnkur#107; ADR 0244). Each entry runs `codex-hook.py <hook> <args>...`
     with the event's input on stdin.
     - Outside a Dan session (no `CODETEAM_SESSION`, `CCDAN_SESSION` after §30's flip), it exits 0 and runs nothing.
     - A hook name holding `/`, or naming no file beside the entry script, writes one guard-log error line and exits
       0.
     - Otherwise it runs the hook with the same stdin and arguments, turns the hook's output into Codex's answer
       for that event (`dan.hooks.codex_answer`), and exits with the hook's exit.
   - Codex reports unified exec to a hook as tool `Bash`, and `apply_patch` as itself. Its spawn and wait tools
     arrive as `collaborationspawn_agent` and `collaborationwait_agent`, which the effort guard below matches.
   - Codex clamps a SessionEnd hook to 3 seconds, so Dan's SessionEnd work must finish within that.
   - **The charter after a compaction.** SessionStart with source `compact` shows the charter again (charter, what it
     does, 5), as on Claude Code. PostCompact cannot do it, because Codex 0.179.0's PostCompact output has no
     `additionalContext`.
   - **The agent-effort guard runs on PreToolUse** for Codex's `spawn_agent` tool, as it does on Claude Code. It
     checks and sets a crew agent's resolved model and effort through `updatedInput` (§31 step 4). SubagentStart
     cannot do it, because its output carries only `additionalContext`.
   - **The review record runs on SubagentStop** (Coord-hooks #45718). On Claude Code it is a PostToolUse hook on the
     reviewer's call, reading the brief and the return. On Codex neither is there: `spawn_agent`'s brief is
     encrypted, in the hook input and in the child's rollout alike, and `wait_agent` returns no report.
     - **Which review.** SubagentStop with `agent_type` `change-reviewer` or `spec-guard-check`.
     - **The return.** It is SubagentStop's `last_assistant_message`, the child's final answer. Only when that is
       empty does the hook open `agent_transcript_path` and take its last final answer.
     - **The unit and the review kind.** These come from the spawn's `task_name`, the one plain field the lead
       sets. Codex allows lowercase letters, digits and underscores in it, and the child's `session_meta` returns
       it as the last segment of `agent_path` (`/root/<task_name>`), which the hook reads from the transcript's
       first line.
       - The lead names a reviewer `<kind>__<unit>`, or `<kind>__<unit>__<n>` when a repeat needs a fresh name.
       - `<kind>` is `counted`, `join` or `resume`.
       - `<unit>` is the unit's name in lower case, with each run of other characters written as one `_`.
       - Any other name records unit `""` and kind `counted`, as a brief with no `Unit:` line does on Claude Code.
     - The lead's text says this on Codex. It is in runtime's Codex rendering of the request lead (step 2).
     - The folder, the zone and what is recorded are as on Claude Code.
4. **Rules and skills: one plugin per team.** Each Codex team has one Codex plugin. It carries Dan's hooks, the team's
   skills and commands (`SKILL.md`, the same files Claude Code loads), its crew agents and the MCP entries its seats
   need. The rules every seat loads travel with the role (step 2). Mootx01's plugin, one source for Claude Code,
   Codex and other harnesses, is the pattern.
   - **Where it comes from.** The agent catalog's generator writes the plugin into the team folder, at `team/codex/`
     beside `team/claude/`, from the same source. The plugin's hooks file comes from a map of Dan hook to Codex event
     that hooks keeps in the repository. The plugin is team setup, so it sits outside every lane's walls.
   - **Its name.** The plugin is `ccdan`, in a local marketplace named `dan-<team>` that points at `team/codex/`, and
     it is installed with `codex plugin marketplace add` and `codex plugin add`.
   - **The marketplace layout Codex accepts** (capture D7):
     - `team/codex/.agents/plugins/marketplace.json`;
     - with the plugin under `team/codex/plugins/ccdan/`.

     Codex refuses a root `.codex-plugin/marketplace.json`.
   - **Enabled only in the team's seats.** `$CODEX_HOME/config.toml` keeps the plugin disabled. Each of the team's
     seat profiles enables it. So another team's seats, and Codex sessions that are not Dan's, never load its hooks.
     A Dan hook started with no Dan seat in its environment exits at once, doing nothing.
   - Loop finds the team's commands and skills in Codex's installed copy of the plugin, under
     `$CODEX_HOME/plugins/cache/dan-<team>/ccdan/<version>/` (capture D5). It never looks in `.agents/skills` or
     `$CODEX_HOME/skills`.
   - **The user's own skills.** Codex also loads `~/.agents/skills` into every seat, whatever `CODEX_HOME` is
     (capture D9). This matches Claude Code, whose seats load the user's own `~/.claude/skills`. Dan does not try to
     hide them.
5. **Where Codex has no hook.** Each lane's preflight checks that PreToolUse fires for every Codex tool that runs a
   command or writes a file (the shell, unified exec and `apply_patch`). A tool it does not fire for is a documented
   limit. Commands are then covered by the PATH shims, as on a harness with no hooks. A file write is named as a
   coverage gap, and hooks closes it at the nearest check Dan already runs on a request's changed paths. No such gap
   stops the Codex team.
   - The capture showed that PreToolUse fires for `apply_patch` and for unified exec, which arrives as `Bash`
     (step 3). The zone guard walls `apply_patch` from the file paths in the patch's headers.
   - **The one limit is `write_stdin`** (Coord-hooks #45718): input typed into a shell that unified exec already
     opened is not a new tool call. The PATH shims cover the commands it runs, and its file writes are the coverage
     gap the first paragraph names, closed by hooks at the check Dan already runs on a request's changed paths.
   - **`shell_command` is not mapped** (Coord-hooks #50046, tptsnkur#110; ADR 0240). No capture shows PreToolUse
     firing for Codex's `shell_command` tool: the one shell capture names the tool `Bash`. So it is a documented
     limit like `write_stdin`, covered by the PATH shims, and hooks maps nothing for it. When a capture shows it
     firing, mapping it is a hooks change under this step.
   - Codex has no WorktreeCreate or WorktreeRemove event. Dan's folders are cut and removed by Dan's own tools, and
     a Codex seat is never started with `--worktree`, so no Dan hook needs those events.
6. **MCP.** With the installer's yes for Codex, Dan adds a server its seats need with `codex mcp add` or in the
   plugin's MCP entry, and removes one with `codex mcp remove`. Servers already there, such as `ccting` and
   `mootx01`, are left as they are. This is the rule ADR 0140 set for Grok Build.
   Runtime checks `codex mcp list --json` before adding a named server. After a successful add it records the name in
   `$CODEX_HOME/dan-mcp-servers.json`, a JSON list; a missing record is treated as an empty list. Runtime removes
   only a name in that record, and removes it from the record after `codex mcp remove` succeeds.
7. **Panes and mail.**
   - Loop delivers mail to a Codex seat with `codex queue --thread <thread id> --message <text>`, Codex's own
     interface, not keystrokes into the pane. A queue call that fails falls back to typing into the pane, as on
     Claude Code, and writes one §28 fault line.
   - **The first mail is typed** (decision codex-first-turn, Orc-Dan #65447; ADR 0292 amendment 1). Codex makes no
     thread before its first turn, so a fresh seat has no thread record to queue to. Starting the seat puts no mail
     into the launch. Loop types the seat's oldest queued mail into its pane, by the typing path below (pane identity,
     the 1 s pause), and marks that mail delivered once, so the queue never sends it again. Every later mail is queued
     to the thread once the SessionStart hook has written the thread record. Loop never sends a prompt nobody wrote,
     and never puts mail text in the launch argv.
   - **Queue reaches an idle seat too** (capture point 4). A queued message starts a turn on an idle thread at once,
     about 3 s later, marked `turn_trigger` `queue`. Sent during a turn, it runs as the next turn. So loop queues to
     every seat, idle or busy, and types into the pane only when the queue call fails.
   - **Codex's own slash commands are typed, everything else is queued** (loop #48349 and #48491; ADR 0197
     amendments 10 and 11). Every queued turn in the capture's rollouts is a model turn, so a queued `/compact` or
     `/clear` would reach the model as text. Loop types only the slash commands Codex itself defines (`/compact`,
     `/clear`) into the pane, with the pause below. Dan's own commands (refocus, prepare-for-compact, start-clean,
     seat-resume) have no Codex slash form, so loop queues them as mail naming the command's file in the installed
     plugin copy (step 4), `Do the steps of <that file>`, with its argument where it takes one. The resume line goes
     the same way.
   - **Pane typing needs a pause.** An Enter sent right after the typed text is lost, so loop waits 1 s before it
     sends Enter.
   - **The thread record** (tptsnkur#106; ADR 0244). The SessionStart hook `codex-thread.py` writes the seat's
     thread beside its context record: the context record's path (`dan.paths.context_state_path`) with the suffix
     `.thread.json`. That is `<worktree's parent>/ledger/ctx-state.thread.json` for a seat with a worktree, else
     `<home>/run/ctx/<manifest stem>-<seat>.thread.json`.
     - It holds `{"harness": "codex", "thread_id": <the hook input's session_id>, "source": <its source>}`, and is
       not written when the input has no `session_id`.
     - Loop reads it through the same path function (`codex_thread_id`). It takes the thread only when `harness` is
       `codex` and `thread_id` is a non-blank string, and it keeps that thread in the seat's session record. Otherwise
       it has no recorded thread for the seat.
   - Pane states for patrol, agent-check, the Escape retry and the status line are read from the pane, as on Claude
     Code. Their Codex text patterns are loop's, taken from the CLI.
   - Compaction is Codex's `/compact` and its automatic compaction. The refocus step before it is loop's prompt, as on
     Claude Code, where Dan has no PreCompact hook either. Loop words it for Codex.
     - **What loop sends** (loop #48151; ADR 0197 amendment 8). Codex's `/compact` takes no argument (loop's capture,
       `panes/compacting-manual.txt`), so a Codex seat gets a bare `/compact`, never Claude Code's command with its
       keep line. Codex's own summary is not steered, so the seat's state comes back from its handoff, which the
       refocus step wrote before the compaction. Loop then queues the resume line as the seat's next mail. That line names the recover command in
       the team plugin's installed copy (step 4, `$CODEX_HOME/plugins/cache/dan-<team>/ccdan/<version>/`), never a
       path under `.claude/`.
   - **The crew agent check** (loop #48151 and #48309, zone/loop 6189abde7; ADR 0197 amendments 8 and 9). A Codex
     seat has no `.claude/` folder, so its expected agents come from the team catalog the manifest names
     (`claude_source`, its `agents/<agent>.md`). That is the one source both harnesses' agents are rendered from
     (step 2). Each is found by its TOML `name` in the team's `$CODEX_HOME/agents/` (step 2), and the file must hold
     `name`, `description` and `developer_instructions`. An expected agent with no such file, or with one of those
     keys missing, is reported as a missing agent is on Claude Code. A team whose manifest names no `claude_source`
     has no list to check against. Its seats are not checked, and the check writes one §28 fault line saying so,
     so the gap is never read as a pass.
8. **Leads and helpers.**
   - A lead and its crew run as Codex subagents (`[features.multi_agent_v2]`, with `[agents] max_depth`). Each
     subagent writes its own rollout, named after its own thread id (capture D2). Its `session_meta` carries
     `parent_thread_id`, and SubagentStop's `agent_transcript_path` points at its file. Loop finds a seat's leads by
     that parent link, never by the file name.
   - Codex 0.179.0 has no command that stops one subagent. Until it has, stopping a lead means stopping the turn in
     its parent seat (Escape in the pane), and loop's preflight names this as a gap.
   - A helper on another vendor's model is a peer seat (§31 step 8).
9. **Quota stalls.** A seat at its limit is in a quota stall, and §31 step 7 applies: the seat switches harness where
   its model is allowed elsewhere, and otherwise stops and is reported. Loop reads the stall from the seat's rollout:
   - **The limit error.** Dan reaches Codex only through the host proxy, where every `rate_limits` field is null
     (capture D3: 0 of 4,774 events), so loop does not read `rate_limits` (ADR 0204). A quota stall is a turn that
     ends on the provider's limit error: an HTTP 429, or an error whose text names a usage or rate limit, as the
     rollout and the pane's error line record it.
   - **A retry is not a stall.** A reconnect that keeps retrying (`Reconnecting... waiting for network`) is loop's
     API-retry wait, as on Claude Code (ADR 0051). Past its deadline, the assignment stops and is reported.
   - **The patterns.** Loop takes the proxy's exact limit error from the proxy's owner, or from the first one a seat
     meets, and keeps it with the other pane patterns.
   - **A switched seat does not switch back by itself.** It stays on the fallback harness for the rest of that
     session, since a move mid-session would cost it its context twice. At its next fresh start, the resolver reads
     the manifest's harness again, and the seat returns then if that harness is available.
10. **Transcripts and cost.** Codex writes each session as
    `$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<time>-<thread id>.jsonl`, with `session_meta`, `turn_context` (the
    model) and `token_count` events. Shared's transcript and cost reader for Codex reads those files. Each turn's model
    comes from that turn's `turn_context`. Its cost is counted under the model's family as shared's routing table
    names it (§31 step 4), `openai` for these models. A resume appends to the same file with no new `session_meta`,
    and the reader does not depend on `session_meta.source` (`cli` when embedded). Codex is moving
    its history into SQLite (`codex migrate-rollouts`). The reader reads the rollout files while Codex writes them,
    and each preflight checks that the version in the install record still writes them.
    - **Cost** (`read_codex_rollout`) takes token usage from `token_count` events only.
    - **The turn reader** (`dan.transcripts.read_codex_turn`, shared 27eaa860a; Orc-Dan #50053, tptsnkur#108; ADR
      0245). Hooks' context and stop checks read a Codex seat's last turn through it, as they read a Claude Code
      transcript. From a rollout's bytes it returns `CodexTurn(context_tokens, reply, tool_calls)`:
      - `context_tokens`: `last_token_usage.total_tokens` of the newest `token_count` event, which is the context
        window now, not the session's running total. It is None when there is no such event.
      - `reply`: the last non-blank assistant reply since the newest user message, from the `output_text` parts of
        an assistant `response_item` message, joined with spaces.
      - `tool_calls`: each `function_call` or `custom_tool_call` `response_item` since that user message, in order,
        as `CodexToolCall(name, input, text)`. A function call gives its name, prefixed `<namespace>__` when it has
        a namespace, and its JSON arguments as `input` (`{}` when they do not parse to an object). A custom tool call
        gives its name and its raw `input` as `text`.
11. **Install and trust.** `ccdan install` (§25 step 4) offers Codex when it finds the Codex binary. It records the
    answer as `codex` in the `[harness]` table (§25 step 1), with the binary's path and version (0.179.0 on this Mac).
    - **With a yes:**
      - It adds Dan's marketplace and plugin (step 4).
      - It marks each seat folder trusted in `$CODEX_HOME/config.toml` (`[projects."<path>"] trust_level =
        "trusted"`), with a TOML parser, as it writes `~/.claude.json` for Claude Code.
      - The person installing approves the plugin's hooks once, in one Codex session the installer opens for that,
        because Codex records hook trust only from its own prompt. Setup copies the trust tables from that session
        into the team's `config.toml` and records the hash of the installed plugin's hooks file (step 1).
      - A Dan release that changes the plugin's hooks asks again at the upgrade. The upgrade installs the new plugin,
        runs the approval, copies the new trust and records the new hash before any of the team's seats starts on
        it.
    - **Never the bypass.** Dan never launches with `--dangerously-bypass-hook-trust`: it would run every enabled hook
      without trust, not only Dan's.
    - **With a no:** nothing is written. A Codex seat then meets Codex's own prompts and cannot run unattended, and
      `init` says so.
    - **The installer is not built yet.** `bin/ccdan:35` refuses `install`, and Dan has only the record reader,
      `lib/dan/team/install.py`. Building the installer is a new order. It is one command, with one step per harness
      behind one interface (house design rule 3). Claude Code's step is the first, and Codex's is the second.
    - **Until it is built,** creator sets a Codex team up by hand, as team setup: the steps above, and the `codex`
      key in the install record. The Codex-only team waits on no installer.
    - **A `CODEX_HOME` per team** (amendment 3). Each Codex team runs with `CODEX_HOME` set to a folder of its own in
      the team folder. Its `config.toml` holds only what step 1's launch check allows: the host policy's provider,
      the plugin's hook trust, `[tui]`, project trust, `check_for_update_on_startup = false`, the plugin's disabled
      entry, the MCP entries, the team's own marketplace and the multi-agent keys. The plugin, crew agents, MCP entries, seat
      profiles and rollouts all live there too. That keeps the team apart from the user's own Codex and from every
      other team.
      - Auth comes from the variables the host policy names, never from a login the check cannot see. Launch
        credentials are inherited through the process environment and never copied into the launch script (ADR 0292).
      - **Which install record** (loop's launcher, 68e81fbb6; ADR 0292). The manifest's `[v2] install_record` may
        name a team's own install record, with `~` expanded. Without it, the host's record is the default.
      - **The version.** A Codex binary whose version differs from the install record still starts the seat. It
        writes one §28 fault line naming both versions, since the capture's findings are version-specific, and a
        tool fault never stops work. Moving to a new version is a setup step.
      - Every `$CODEX_HOME` in this section means the team's.
12. **One scratch capture settles the open points.** It was done on 2026-12-23 (loop #45620; amendment 4 folds its
    findings into the steps above). Its follow-up on trust (31603c7c3, amendment 6) settled step 1. One loop lead runs a scratch Codex 0.179.0 session on synthetic
    content only: no cloud agents and no live team (creator #45484). It answers the points §33 leaves to the CLI:
    - whether a plugin carries custom agents (step 2);
    - whether a plugin enabled only in a profile loads its hooks there (step 4);
    - whether PreToolUse fires for `apply_patch` and unified exec (step 5);
    - whether a queued message reaches an idle TUI thread (step 7);
    - that the rollouts are written (step 10).

    The pane recordings and rollouts go into `v2/tests/fixtures/codex/`, with credentials, personal paths and account
    data removed. Every lane reads the answers there, and none runs its own probe (rule 10).
    - **Hook trust in the capture.** The capture runs in a throwaway folder under `/tmp` whose only project hooks are
      its own probe hooks. It may run with `--dangerously-bypass-hook-trust`, since it is not a seat and the only
      hooks without trust are its own. Step 11's "never the bypass" binds seats.
    - **The go.** Creator confirmed the capture on this Mac's Codex (#45484), so it waits on no one else.
