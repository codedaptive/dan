# Branch flow v5.5: zones, squash landings and jj

Status: written with Bob 2026-11-10. It replaced v5.4, which no team runs and Dan no longer carries (ADR 2029).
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
   - **A test result** carries to a new commit whose covered inputs did not change. ccjin answers it from its `proven` receipt (principle 8). After a rebase it also carries to the rebased request wherever the zone's new commits and the request do not touch (§5 step 2; Bob, 2026-12-12, global rule 19).
   - **A Tao-check record** carries when the request's own patch is byte-identical (§5 step 1).
8. **Jin decides which tests run** (Bob, 2026-12-11, creator #31538, required): "a test can only run if it can be proved to be required; Jin will not run a test that is not needed; we have to use it correctly."
   - **Through ccjin only.** Every test the pipeline runs goes through ccjin: `ccjin run` before a team's gates switch to Jin 2.0, `ccjin prove` after (below). That covers G1, G4, G7 and the landing's other test runs, G9's validation run, zone-check's test part and `make accept`. No step calls a test runner directly (`cargo test`, `pytest`, `swift test`, `go test`, `xcodebuild test`, a make test target). The one exception is a hand step under Bob's house rule 2, taken when Jin itself is the blocked tool (ported from Dan 1.x, ADR 2025):
     - **The record.** An orchestrator writes one TOML file in `<team home>/team/hand-steps/`, naming the folder, the blocked tool, the reason and who wrote it, with `written` and `expires` times no more than 4 hours apart. Only the orchestrator seat writes there; the zone guard refuses any other seat's write.
     - **What it lifts.** While the record is live, the zone guard lets a direct test run through when its working folder, and each argument and option value that names a path (absolute, `~` or with `..`), lie inside the record's folder. The run's `VAR=value` prefixes are ordinary inline arguments and this bound does not judge them: `PATH=$PATH:/opt/homebrew/bin`, `TMPDIR=<the seat's scratchpad>` or `PYTHONPATH=...` passes (Bob, 2026-12-24, via creator #5879: correct false refusals, including inline arguments; ADR 2033). The guard's walls still judge where any write lands, as for every command.
     - **It lapses by itself,** so no guard is left off. The run's output is evidence labelled `by hand`.
   - **ccjin's verdict stands.** Every gate accepts ccjin's verdict as it stands. No gate keys a test result on a commit or a whole tree: ccjin keys it on the check's covered inputs, and runs a check again only when those changed or its last receipt is not `proven`.
     - **The one exception: a rebase at join** (Bob, 2026-12-12, global rule 19: "A rebase retests only where it touches the request"; land #33670). After a rebase, ccjin reads a check as not `proven` when the zone's new commits changed its covered inputs, even where the request touched none of them. At the join, such a check stands on the `proven` receipt the request earned on its own base, unless the two changes touch in its covers (§5 step 2). Both sides were already proven, so the rerun would prove nothing new. When the join cannot tell whether the two changes touch, it refuses with a hard error and runs nothing (§5 step 2); it never falls back to running every check ccjin reads as not `proven`. Every other gate takes ccjin's verdict as it stands. Under Jin 2.0 this exception is not needed: Jin's own pick makes it (below).
   - **Under Jin 2.0** (Bob approved SPEC-jin-2.0 on 2026-12-13, draft 25, with its detail rules: SPEC-jin-2.0 §12 and SPEC-jin-2.0-detail-rules §10, "Gates"; ADR 0156). A repository's gates switch once its Jin 2.0 recording has completed on that machine with no oversized unit left (SPEC-jin-2.0 §14; Dan first, at J7 of the 2026-12-13 Jin and Ting plan). The switch is per team (creator #34732; Orc-Dan #34741):
     - **The key.** The switch is `[land] jin = 2` in the team's manifest, which land reads with `dan.manifest.landing.jin2`. An absent key means Jin 1. Creator sets it when the team's recording completes, as team setup.
     - **Both paths until the last team.** Land keeps the Jin 1 gate path for every team without the key, and runs the calls below for a team with it. The Jin 1 path is deleted when the last ccjin team switches.

     From the switch on:
     - **The calls.** For a request, at G1 and again after every move onto a moved zone, land calls `ccjin prove --base <zone tip>` in the request's folder. When land builds the publication tip in its integration worktree (G7), it calls `ccjin prove` there. Before it publishes, it calls `ccjin proven <exact publication tip>`, and it publishes only when that exits 0 at that moment. Bisection answers only from `ccjin proven` over the candidate commits and starts no runs. Every other test run this spec names (zone-check's test part, G4, `make accept`) is a `ccjin prove` in its own folder.
     - **The exits.** 0 passes, also when nothing needed to run. A rebase where the two sides do not touch proves at once, which is global rule 19 under Jin 2.0. 1 fails. 3 is Jin's refusal: it goes to the lead with Jin's fix and does not pass, and at a join it is the hard error of §5 step 2. 4 goes to creator and does not pass. 5 means work remains: the gate repeats the same command once, and a second 5 fails the gate with Jin's "Work remains in <worktree> …" line, so the owner runs `ccjin prove` there until it no longer exits 5.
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
| ZUT | Zone unit test: tests the files you change |
| ZIT | Zone integration test: tests the zone's own functions together, inside that zone only. A zone may have none |
| Integration test | A test that crosses zones: a changed function and the code that calls it. Written by Nagatha |
| Full build and test | Every test, including slow and validation tests, on alphaLLM |
| squash | One commit holding a zone's finished work, on top of origin, with a permanent jj change ID |

**A test's group is its folder** (Orc-Dan2x #2817, from shared's squash vvytsmkp). A test file's group is the
deepest folder in its path named `unit`, `integration` or `validation` (`dan.paths.moves.folder_kind`). A file under
none of these folders runs as a unit test. A marker in the file never sets its group, so a suite in a folder with no
group name, such as `lib/dan/contracts/`, runs as unit tests whatever it is marked. To run a test as a zone
integration test, put it in an `integration` folder; never mark it. Landing's repository test steps select only
files in the requested group, including on a narrowed run. A test root whose folder names another group is omitted
from that group's plan. A step whose record says `NO TESTS` is reported as `NO TESTS`, not as a failure.

When a landing test root is a package, each direct child containing a git-tracked `Package.swift`, `Cargo.toml`
or `pyproject.toml` is also a test root, subject to the same skip and reach selection. This includes Swift child
packages as well as Rust and Python packages.

For landing's nested Rust test-folder selection, the enclosing Cargo manifest must declare a `[package]` table;
a virtual workspace, missing or malformed manifest is not a package. The folder must be below that package's
`tests/` directory and contain a Rust source file. A folder with its own `Package.swift` is not treated as a nested
Cargo test folder. Package lookup stays within the worktree and respects a tracked Python package boundary. When the
package itself is selected, its nested Rust test folder is not planned as a duplicate step. Package lookups are reused
within one zone-test plan and refreshed for the next plan.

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

Every ZWT and RWT is made in this order: the manifest's `[root_links]`, then `[land] prepare` (when its key file changed), then its Ting registration (§14 item 3). Prepare comes after the links because it can need them: FulcrumKit's `Package.swift` reads `../../moot-pin`.

alphaLLM keeps its own plain git clone and does not use jj.

Measured 2026-11-10 (moot): the full checkout is 0.88 GB, of which about 650 MB is docs and about 185 MB is code. Each work order tree today also carries an 843 MB CodeGraph index; 51 trees hold about 43 GB of indexes.

## 4. Stage 1: Request

**Who:** the request lead and its crew (Bob's request lead loop). **Where:** the RWT.

1. The RWT is made at the zone's newest commit: `jj workspace add <folder> -r <zone> --sparse-patterns empty`, then `jj sparse set --add` for the paths the request needs. Folders are made one at a time. A cut never takes the landing lock, and never waits for its zone's ZIT lock (Bob, 2026-12-01, creator #22757 (c)). It works out the folder's paths under no lock. When it also widens its zone's folder, it only tries the ZIT lock and holds it just for that widen; while a ZIT run, a join or a squash holds the lock, that widen is skipped, and the zone's next ZIT run widens the folder when it starts (Orc-Codeteam-jj #22918, on Coord-land #22917). So a cut waits for no landing and no ZIT run, no landing waits for a cut, a ZIT run waits at most for one widen, and a running ZIT never has its folder changed under it. On a team whose history is `ccwuji`, a cut waits for Wuji's folders lock only while one folder operation holds it (a landing's move widen, `ccwuji folder refresh`, is one such operation), with no deadline (SPEC-time-limits §3.2); it never waits for the landing lock, a ZIT run or a landing's gates (Coord-land #27331). A ZIT run waits for that lock the same way, with no deadline, so another zone's folder operation never refuses it. It takes its zone's ZIT lock for each try only and releases it while it waits, so no join, squash or move of its zone waits behind the wait. The zone folder's first-use add before the run waits the same way (Coord-land #27601). A file the lead creates outside the sparse set joins it at the next folder-widen, when the zone's walls match it and git does not ignore it.
   A zone may hold several requests at once, and their leads run side by side, even on the same files: overlap never makes a request wait (Bob, 2026-11-30, creator #22139 (A) and #22162). The later one to join rebases onto the zone, and a conflict goes back to that request's lead (Stage 2 step 2).
   **The cut writes the task down** (Bob, 2026-12-10, via creator #30157, on the Dan charter's "what it does" 2). `codeteam-land <manifest> wo-cut <zone> <request> --goal "<what the request is for>" --done "<how to tell it is done>"` keeps both, as given, in the request's record (`<team>/land/wo/<request>.json`, keys `goal` and `done`), beside the paths the folder may change, which the record already holds. A cut missing either, or given an empty one, is refused before any folder is made, and the refusal names what is missing. A cut for a request whose record already holds both (a lead resumed in a new folder, §6 step 3) needs neither again. A cut the landing tool makes for its own steps (`--staff-as-orc`: the docs pass's stamp) needs neither: it starts no lead and carries no task to write down. A seat's cut, the designer's or a staff seat's included, gives both like any other. The lead is briefed with both from the record.
2. The lead plans, codes and tests by its loop.
3. **G1, ZUTs.** The unit tests of each changed file, plus every test the request added or changed, and nothing more (Bob, 2026-11-29, creator #21424 item 2). No other ZIT or integration test runs here, even when CodeGraph names it for a changed file: ZITs run at G4, and integration tests run once, at G7. Not green: root cause, then fix or return.
4. **G2, change review.** The change reviewer judges the code with G1's records. FAIL: the lead reworks, up to 3 tries. Fixes go into the request's own commits that last touched those lines: the lead runs `codeteam-land <manifest> absorb <request>` (Orc-Codeteam-jj #26252, from Coord-runtime #26236).
   - **The range starts at the request's own start** (creator #26232, from tessera #21176). The step absorbs the folder's unsaved changes into the request's own commits: those after the commit its record names as their start (`zone_boundary`, set at the cut, moved by each join, `cmd_join.py`), through the folder's last commit. For a set member it leaves out its partners' commits, as the join does. A hotfix's move of the folder (§22 step 5) records the start again, so the record is never stale. So do a publish's zone moves (§9 step 3; land's docs-boundary-fix, ADR 2030): once the moves end, a failed one included, each live request record of a zone that was moved, a held one too, takes its folder's base from `ccwuji status` when all three hold: the status is not a paused replay, that base differs from the recorded start, and it is an ancestor of both the folder's last commit and `zone/<zone>`. Otherwise the start is unchanged: a zone that moved under a folder that did not move keeps its folder's start, and no commit that is the request's own is left out. The record's `base` is not changed. The step reads the range from the record, so no lead names it. The range is never `<zone>..@`. When a publish moves the zone onto the new origin (§9 step 3), an open folder still sits on the zone's old commits, so that range takes in other requests' old commits; absorb rewrote them, and in tessera's tools zone three request folders went divergent and conflicted and were cut again by hand.
   - **The step is built** (`cmd_absorb.py`; set ccwuji-switch part 1, main 7462dd0a). So the zone guard refuses a lead's own `jj absorb`, as it refuses the other verbs the landing script runs, and the role words name the step. Before it was built, a lead ran `jj absorb --into '<zone_boundary>..@'` with the commit from its record (`<team>/land/wo/<request>.json`), a set member `jj absorb --into '(<zone_boundary>|<partner side>|...)..@'`, and the guard held it to that form (hooks #26297).
   - Under ccwuji, `ccwuji absorb` takes no range: its own is the request's, by construction (Wuji ADR 0049: the commits between the record's base and the request's tip, less those a join already gave the zone).
5. **A comment-only request does not go through the crew** (Bob, 2026-11-18, creator #4750, D574: "Only changes to code go back through the entire process"; creator RULING #6257, 2026-11-19). #6257 reads: "A comment-only change goes through codeteam-land doc-fix (Bob, 11-18); make sure the v5.5 leads route it there." Creator clarified it (RULING #6460, 2026-11-19): #6257 named the wrong tool and meant "not the full request crew"; Kong's own doc and comment fixes go through his fold (§11, "Kong's fold"). The v5.4 `doc-fix` command is gone (ADR 2029). A comment-only change is committed by the zone coordinator in the request folder and goes up by the normal v5.5 road; no new tool.
   - **What takes it:** a request that only rewords comments or docs, including a fix-forward for a comment or doc finding. The test is §8 step 5's, applied to the request's change, with its code exceptions and its spec and rule `.md` files, both listed there. Anything else is code and goes through the whole of this stage.
   - **Who:** the zone coordinator owns it from start to join. One comment-integrity run makes the edit in the RWT, and the coordinator commits it there (creator #6460); it goes up by Stage 2 and the zone's squash. No lead, preflight, test-writer, coder or change reviewer is started, and the lead's Kong check (`spec-guard-check`) does not run. G1 and G2 do not run, nor G1 again at Stage 2 step 2. The coordinator joins it to the zone as Stage 2 says, in the lead's place.
   - **Not settled this way:** a comment-integrity FAIL, a join conflict, or a G4 failure the change is traced to makes it an ordinary request: the coordinator starts a lead with the record, in the same RWT (for a G4 failure, in a new one: Stage 3 step 3), and this stage runs whole.
   - **What still runs:** Kong's approval of the zone's squash (G5) reads it like any other change (§8 step 5), and G9 tests it with the rest whenever Stage 7 starts a run (Stage 7 step 1 starts none for landings that changed neither product code nor a validation test).
6. **Docs are written once per zone, at squash time** (Bob, 2026-11-24, STEP1-creator-2026-11-24 B.3). §26 replaces this step for the SPEC and README files and the examples: the docs seat writes them from what landed, and a request folder may not write a `SPEC*` or `INTERFACE*` file (Bob, 2026-12-11, creator #31380). A zone's interface promises are sections of its SPEC, and there are no hand-written INTERFACE files (§26 step 2). For any other doc file: a request does not edit doc files; its lead puts the doc wording in its hand-back. The zone coordinator applies every hand-back's wording in one pass, then makes the zone's squash. It applies the wording in a request folder of its own (`wo-cut`, commit it there, join), never in the zone folder: the squash takes only the commits under the zone's bookmark (§7 step 1), so an edit left in the zone folder's working copy does not go up. A comment-only request (step 5) is not held to this: its change is the wording itself, so it edits the comments and docs in its own folder, as step 5 says (S-109).
7. **Withdrawn by §26 step 6** (Bob, 2026-12-11, creator #31380): a lane's request writes no SPEC file, and the docs seat writes it after the code lands. This replaces the earlier rule that a lane's SPEC commit rode in its own request (creator #20142).

## 5. Stage 2: Join the zone

**Who:** the request lead (the zone coordinator, for a comment-only request: §4 step 5). **Where:** from the RWT onto the zone.

1. **G3. A join never waits for a running ZIT run** (§30 step 1: unit pass, then join at once; Kong #8574, Orc #8578; ADR 2040 amendment 2). The run tests the commit it started on, and a join only moves the zone forward from that commit, so the commit under test never changes. The zone's next ZIT run tests the new tip (§6 step 2). The join still excludes the steps that rewrite the zone (a fold, a squash, a move) and other joins of its zone, as before; only a running ZIT no longer holds it off. How the landing tool divides its locks to do this is the tool's choice, written in its commit.
   - **The Tao check comes first** (Bob, 2026-12-10, via creator #30157, on the Dan charter's "what it does" 3: in the request's folder the change is checked with `cctao check`). The join refuses, before anything moves, a request whose last commit has no passing record of `codeteam-land <manifest> tool-check` (the team's `cctao check`, or its `[land] check_command`) run in the request folder on that commit's tree. Passing is tool-check's exit 0: clean, security findings only, rule findings only, or rules that cover nothing. A rule finding of any kind, about form or about code, warns and is counted, and never refuses: only a failing test or a failing build stops work (Bob, METHOD-no-false-stops, 2026-12-18; Dan 1.x b33e6c3f2, ported by Coord-land #3189; ADR 2016). Each one is recorded as warned. **One named exception: the declared layout.** A file the request adds outside the repository's `layout.toml`, or any file under an `output` glob, fails tool-check, so the join refuses it (Bob, 2026-12-23, via creator #2354, which came after METHOD-no-false-stops: "anything not listed is refused", at save, join and land; SPEC-repo-layout §3; ADR 2010). The refusal names the path, the rule it broke and the allowed places. The lead moves or removes the file, or asks the designer for a layout change. The squash (G4) and the landing (G6) check the same rule (SPEC-repo-layout §3); what G6 does with a refused squash is under §8 step 1, "The layout check". A repository with no `layout.toml` is not checked. A security finding never refuses either (rule 12). A report whose findings contradict its exit is a tool fault (could-not-run), never a pass. So tool-check records each run's result with the tree it checked, a clean run too; before this it recorded findings only. A run limited to paths, as in a `wo-cut --paths` folder, is recorded only when its paths cover every file the request's own diff adds or changes; one that does not cover them records nothing, and the join refuses (land's cut-paths-tool-check, f86db287c; Orc-Dan #32271). A covering path run is enough here even though a rule that reads across files sees only its paths: it has seen every line the join guards, and widening every `--paths` cut to the whole tree for a whole-tree check would make each such cut whole (the commit's `Chose:` line). The refusal names the command to run. A move onto a moved zone (step 2) keeps the record when the rebase is clean and the request's own diff is byte-identical to the one checked, as G1's records stand. It holds for every join: a comment-only request's (§4 step 5), whose coordinator runs the check before joining, and the tool's own join of a folder whose lead ended (step 5), which runs the check first and leaves a folder that fails it for the coordinator.
2. If the zone has moved since the RWT was made, move the request's own commits onto the zone's newest commit, and G1 answers through ccjin on the rebased code (the first bullet below). Originals that any of the zone's squashes since the folder was cut already carries are dropped, never replayed, whether that squash is out, published or withdrawn (a withdrawn squash's content stays on the zone, §7 step 6); the tool records which originals each squash carries, at the squash and at each rework, and no publish or withdraw clears that record (a withdraw's `jj metaedit --update-change-id` keeps the squash's evolog link, so the walk below still finds its originals; the record is what the join reads besides the walk). A request commit whose exact version the zone already holds rewritten is dropped the same way: one that is a predecessor, in the evolog, of a commit in `::<zone> ~ ::<request>` (a squash copy, a land merge or an earlier join's rebase copy). A pure rebase of such a version, with no change of content or message (evolog steps with an empty inter-diff and the same description, as an earlier conflicted join leaves), counts as that version. An amend made in the folder after that, a new commit of the same change with any change of content or message, is the request's own and is rebased. Only the request's own commits are rebased (`jj rebase -s <first own commit> -o <zone>`), and the dropped originals are abandoned. With no squash past the folder this is the plain move (`jj rebase -b <request> -o <zone>`). A folder left behind by an earlier conflicted join is moved first (exit 3), then joined.
   - **An old-base folder is moved before it is proven** (Dan 1.x 203908841, ported by Coord-land #3189; ADR 2016).
     This holds on a team whose gates run under Jin. Without Jin, this step already moves the folder before the
     join's tests run, so nothing here changes (Coord-land #3282).
     When the zone's tip is not an ancestor of the request's HEAD, the join first moves the request onto the zone,
     then proves it with `--base` set to the zone tip it read at the join. So a folder cut before a zone-wide
     fix is proven with that fix, not refused. The stored `zone_boundary` becomes the tip only after a clean move.
     tool-check measures a request folder's own changes from `git merge-base HEAD zone/<zone>`, never from the stored
     `zone_boundary`.
   - **G1 after the rebase runs only where the two changes touch** (Bob, 2026-12-12, global rule 19: "A rebase retests only where it touches the request"; creator #33495; §1 principle 8). The zone's new commits are already proven, and the request is already proven on its own base. So the join takes Z, the files the zone's new commits changed, and R, the files the request changed. On a team that runs ccjin, it runs again, with `ccjin run`, only the request's checks whose covers hold a file in both Z and R, or a file on one side that `ccting affected` says the other side's changes reach. Every other check of the request stands on its receipt. When no check is in that set, nothing runs again: the request's G1 receipts stand and it joins at once. No rule asks for G1 to be fresh on the exact commit, and no G1 result is keyed on a commit or a whole tree. This replaces two earlier rules: G1's records stood only when the request's own diff was byte-identical (creator #20142), and then (Bob, 2026-12-11, creator #31538) every check whose covered inputs the rebase changed ran again, which retested the zone's own proven changes at each rebase.
     - **A pick it cannot make is a hard error** (Bob, 2026-12-12, the jin-refuses brief, rule 2: "Can't pick the tests = hard error, naming the cause and the owner … Nothing runs. Never a fallback to more tests."; creator #33806). The join cannot pick the set when `ccting affected` cannot answer for a file in Z or R: a call in it that ccting leaves unresolved, or an index ccting reports incomplete. `ccting affected` marks nearly every answer `complete: false` and gives its reasons; each kind counts as follows (ADR 2050). *Which files are tests:* the join passes `--filter` with each of the team's test-file globs, quoted: the default test-file names and each `[land] test_globs` entry. ccting honours only the last `--filter` it is given, so the join makes one `affected` call per glob and merges the tests. Without a filter ccting counts every file under a tests folder as a test and never walks past one, so a shared helper there (`tests/unit/landing_cases.py`) hides every test that imports it: on `membership.py` that dropped `test_land_folders_ccwuji_join.py`, which `--filter 'test_*.py'` finds. *Cut short:* the join asks with no depth cap that cuts the reach short, since a capped answer drops real tests (on `join.py`, depth 5 missed four tests that depth 50 found); an answer ccting still cuts short refuses, and the owner is Ting. *Not indexed:* refuses when a file of Z or R is missing from the index while files of its kind are indexed, owner Ting; an unindexed file outside Z and R does not count. A file of a kind Ting does not index at all (an extensionless script in `bin/`, `.sh`, `.toml`, `.json`) has no dependents in the answer, so it counts only by direct overlap: a file both sides changed. *Unresolved:* a name from outside the repository (the standard library, an installed package) never counts, since it reaches no test here; an unresolved call into this repository's own code refuses. ccting reports the two kinds only as one count, so the join cannot yet tell them apart. *Bob's exception* (Bob, 2026-12-26: "When Ting returns a test selection on rebase, unresolved references alone may no longer block the join."). When ccting returns a selection, the unresolved reason alone does not refuse. The join records the largest unresolved count of any answer as `unresolved` in the work-order record, sets `selection_incomplete` while it is above zero, resets both on each run, and prints `selection incomplete WO: ccting left N references unresolved; the selected checks run and the zone's tests stay required`. An unresolved detail whose first word is not a number is unreadable and refuses. The join keeps the test-file filter, runs the selected checks, never widens the run for unresolved references, and never reads an answer ccting could not give as a selection; the zone's tests stay required (§6). Every other refusal stands. The exception ends when ccting tells outside references from unresolved calls into this repository's code; from then on only the latter refuse. Then the join refuses: nothing runs, the request is not joined, and its folder and commits are kept. The refusal names the cause, with the files that hold the unresolved calls, and the owner of the fix. For a call ccting cannot read in this repository's code, such as Dan's `host.<name>` calls or a port bound at program start, the owner is Ting, and creator carries it there; no lane in this repository holds Ting's settings. For an incomplete index, the owner is Ting. This replaces land's fallback, which read an unresolved answer as no answer and ran every check of the request that ccjin read as not `proven`: on this repository, that ran whole groups for 45 minutes at a join.
     - **With Jin off** (`land.jin = 0`; global rule 16; land #10376, Orc #10377, ADR 2050). No check has covers, and nothing runs `ccjin run`, so the covers clause above does not apply. The request's G1 is one check: its tool-check, run through the team's Make targets. Its cover is R together with the tests `ccting affected` names for R. The join runs G1 again when that set shares a path with Z together with the tests `ccting affected` names for Z; otherwise G1's record stands and the request joins at once. The rules on picking (filter, cut short, not indexed, unresolved) hold as above. A data file the tests read but Ting does not index (`.json`, `.toml`) has no dependents in the answer, so it meets the other side only by direct overlap, and a change to it otherwise carries without a rerun. That is within global rule 19: the zone's tests start on the joined commit (§6, G4) and cover what this misses, so a rerun here would prevent no unrecoverable error (global rule 10) (Kong, land #10738).
     - **A zone that keeps moving** (Kong, land #10376). The join moves the request onto the zone's tip and tries again up to 4 times in all. When the zone has moved again after the fourth try, the join exits 7: the request is rebased onto the last tip it read, the G1 result for that move is carried, nothing is joined, and the line says to join again. Exit 7 is new; exit 6 stays unused, since §5 step 4 retired it from the removal at join. Exit codes belong to each command: `zit` and the zone push keep their own 7, not landed (the push or its read-back failed, §30), and a join's 7 never reaches them. The join names its own code, not the shared not-landed constant (Kong, land #10738).
     - **Under Jin 2.0** (§1 principle 8, "Under Jin 2.0"; ADR 0156). On a team whose gates have switched, the join's G1 is `ccjin prove --base <zone tip>` in the request's folder. Jin's registrations make the pick this bullet describes, test by test: a test runs only when a file it is registered on changed, every file it compiles or loads (SPEC-jin-2.0 §2 rules 1 and 5). Jin's refusal (exit 3) is the hard error above. A level Jin does not list is not that refusal: Jin answers it as a tool fault, exit 4, with `fault.reason` `unknown-level`, a `slower_path`, and a refusal that names the level (Jin 2.0.15; ADR 2008).
     - **The count of rebases** (land #33670, loop's patrol-rebase-age). Each join that answers moved adds one to the request record's `rebases` count, an integer in `<team>/land/wo/<request>.json` (§4 step 1), which starts at 0. The patrol reads it and flags a request rebased 3 or more times. Under this rule that should be rare: it means the two sides keep touching, and the request needs a look.
   - A conflict is recorded in the commit and listed, and the join goes back to the request's lead. The lead resolves it, then runs G1 again. A resolution made on top leaves the older commits that hold the conflict marked conflicted, and the join refuses them. So when the folder's last commit is clean, the lead folds them with `codeteam-land <manifest> fold <zone> --wo <request>` (§9 step 3, "Conflicts a later commit already resolves"), then joins again. The fold leaves the folder's tree as it is, so G1's records stand.
   - Tests fail: back to the coders.
3. Move the zone forward to the request's last commit (`jj bookmark move <zone> --to <request tip>`). The join pushes nothing: the zone's push comes after its zone tests pass (§30 step 1).
   - **Nothing to join** (shared's join-no-commits-not-joined, Kong #33405, Orc-Dan #33407). A request with no commits of its own has nothing to move. The join answers `not-joined`, the zone stays where it is, and step 4 does not run: the folder and its branch are kept. The folder may hold edits the lead never saved, and removing it would lose them. The lead saves and joins again, or gives the folder up with `folder-remove --drop` (step 4).
4. **The join removes nothing** (Bob, 2026-12-25, via creator #7646: "No early folder removal at join"; §30). Exit 0 means the request joined with its folder kept until its zone lands; exit 6 is gone. The join holds and raises the folder's security findings for the zone's publish. The folder stays until its zone landing is read back from the remote (§30 step 1), and is then removed in full, build output, caches and scratch included (§30 step 3). This replaces the removal at join (Bob, 2026-12-15, creator #35013; Dan 1.x ADR 0158, ported by creator #2738). A request that is closed or withdrawn is retired as §30 step 5 says: work that never landed goes to the remote first. On a team whose history is `ccwuji`, Wuji refuses to remove a request folder whose work never joined, since its branch is not in the zone. Such a folder, given up, is removed with `codeteam-land <manifest> folder-remove <wo> --drop --reason <why>` (creator #28913, Orc-Codeteam-jj #28916, Coord-land #29274), after §30 step 5 has pushed its unique commits. That runs `ccwuji folder remove <path> --drop`, which also keeps the branch's tip under `refs/wuji/dropped/` (Wuji ADR 0071). The reason is kept in the request's retired record. Without `--drop` the folder is refused, as before. The tool does this, and no agent is told.
5. A lead joins finished, committed work at once, even if something else is not ready: the zone's squash is what waits. A folder whose lead has ended without joining is joined by the tool if its work is committed, and abandoned otherwise; no message wakes anyone for it (Bob, creator #14925).

## 6. Stage 3: Zone integration tests

**Who:** the zone coordinator. **Where:** the ZWT.

1. Put the ZWT on the zone's newest commit (`jj new <zone>`).
2. **G4, ZITs.** Run the zone's ZITs, inside the zone only. Joins go on while they run (§5 G3). A run tests the commit it started on. When it ends and the zone has moved since, the next run starts at once on the zone's newest commit (§30 step 1). This loop has no bound (land #9034, Orc #9037): each join is a new commit that needs its test, and the loop ends when joins stop. It starves nothing, because a run that passes lands the commit it tested (§30 step 1) whether or not the zone has moved since. A G4 that selects nothing to run passes only when the zone holds no integration test file; a zone that holds one and selects nothing fails G4 (Bob, 2026-12-07, through creator #25410 (2): "Only a zone with no tests at all may pass with none"; narrowed by Bob, 2026-12-08, through creator #26260: only integration-group test files count). A zone that holds only unit or validation tests passes: G4 runs ZITs, and its unit tests still run at G1, so no test is skipped. The integration test file, the zone's own files and the failure line are as SPEC-tatertot-stage5 §2 (G4) gives them, on a team that runs ccjin or not. On a team without ccjin, G4 has selected nothing in two cases: it builds no zone-test step (no test root of the zone applies), or every step it ran has a test record that says `NO TESTS` (the run started and found no test, as ccjin's exit 4 does, SPEC-tatertot-stage5 §2). In either case G4 prints `no zone integration tests` and passes only when the zone holds no integration test file, and fails when it holds one. This is G4's rule; it does not change which steps a landing's reach builds after G4.
   - **A failed receipt answers no verdict here either** (creator #29792, REQUIRED, from moot #29753, #29755, #29775 and #29783 and Orc-Jin #8183; Orc-Codeteam-jj #29801; creator #26919 item B). On a team that tests through ccjin, a check whose last receipt records `failed` or `broken` (ccjin's record of a fault of the machine), or `flaky` where flaky does not count, is not answered from it: G4 runs that check again with `ccjin run --fresh <check>`, as G7 does (§8 step 3, rule 2). A `proven` receipt still answers. `codeteam-land <manifest> zit <zone> --fresh` runs fresh each check G4 selects whose last receipt is anything but `proven`, a counted `flaky` included, for a fault of the machine rather than the code (a full disk, memory run out). A `proven` receipt answers even under `--fresh`: the charter's always-true 7 runs a check again only when the files it covers have changed or its last run failed (Bob, 2026-12-10, via creator #30157, decision 3 of the Dan gap list; Orc-Codeteam-jj #30163). At moot on 12-10, a check that failed on a machine fault was answered from its failed receipt at each zit ("nothing it covers has changed; not run again"), with no way to run it again, and moot's develop Rust fix waited behind it.
3. Fail: the fix is a new work order cut from the zone's newest commit (Stage 1 step 1), which holds the joined commits, and its lead is briefed with the records (Bob, 2026-12-25, via creator #7646: "No reopening or reusing landed folders. All further edits are new work orders cut from the zone."). Nothing is pushed. The folders of the requests that joined stay until a zone commit holding their work passes and lands on the remote (§30 step 5).
4. Pass: the passing zone commit is pushed to the remote and read back, which is the zone landing of every request it holds (§30 step 1), and the zone may send its work to Kong (Stage 4). Neither waits for the other.
   - **A pass stands when the restore after it fails** (creator #2821, porting Dan 1.x's SPEC v5.5 §28 step 3 and
     its ADR 0199).
     - A zone integration test run's pass is recorded as soon as its tests pass, for the commit they ran on.
     - The folder restore that follows waits on a held lock and tries again, as every lock wait in this spec does.
     - Any other refusal it meets is a named tool fault, reported on its own line and never as a test result.
     - Neither takes the pass back. The pass is about the tested commit, not the folder's later state, and erasing it
       would rerun the zone's tests for a tool fault (§1 principle 7).
     - **The exit** (Coord-land #3313, from Dan 1.x ab31e0c21 and 9fe47bb7d). When the tests passed but the restore is
       still refused, `zit` exits 5, `REFUSED`, not 3. It prints the restore fault apart from the test verdict, and
       writes one fault line (§29). So the coordinator sees a green zone whose folder may still hold the partner merge,
       and does not mistake it for a failure.
5. If the ZWT was moved onto a new origin since its last ZIT pass (Stage 6 step 3), G4 runs again before Stage 4, for the checks whose inputs the move changed (§1 principle 7). A move that changed nothing in the zone's reach leaves G4's record standing, and nothing runs.

## 7. Stage 4: Approval

**Who:** the zone coordinator makes the squash; Kong reviews, his comment-integrity subagent fixes doc and comment findings, and his test-mover helper moves misfiled tests (step 3). **Where:** the shared repository; Kong reads with no folder, and each of his fixes is made in a folder of its own (step 3).

On a team with approval by the landing tool (`[land] approval = "scripted"`), §21 takes the place of steps 2 to 5: the tool approves the squash, and no model reviews it before it lands.

1. Make the squash on the current origin from the zone's own changes:
   - `jj new <origin> --no-edit`
   - `jj squash --from '<origin>..<zone>' --into <squash>`
   This moves the zone's changes, not its files, so work that landed meanwhile is never overwritten. The zone's emptied commits are abandoned.
   Then the zone's bookmark is set on the squash and the ZWT is put on it (`jj bookmark set <zone> -r <squash>`, `jj new <squash>`), so the zone keeps its work until it is published (Stage 6 step 2).
   A squash takes only the work that has joined, and a zone may be squashed while request folders are open (Bob, 2026-11-23, creator #14219; replaces R-40 item 2's wait for the squash). With a folder open, the squash is built from copies of the joined commits, and the originals under every open request folder stay untouched until that folder joins; its join then drops the originals that squash, or any later one of the zone's, already carries, moves only the request's own commits onto the squash (Stage 2 step 2), and leaves the folder to wait for its zone landing (§30). Making the squash rebases no open folder: jj would move it under its agent (§9 step 4), which split mortar's WO-join-1c into a divergent change (S-26). The builder's real-jj test proves it: open a folder, squash, edit in the folder, then join it, with no divergent change.
   A rework (`codeteam-land squash` while the zone's squash is out: the work joined since is folded into it, keeping its change ID) also takes only the zone's joined commits, and leaves every open request folder of the zone where it is. That holds whether or not a lead runs in the folder, and whether the folder was cut from the squash, from work above it, or before it. Nothing is moved under a working lead, and no request folder holds the rework (Bob, 2026-11-30, creator #22110 (1), from Tessera #18332, where a found-work folder held a milestone's re-squash; this replaces the rework's move of the zone's folders and its exit 3 for a running lead, creator #21358). Each such folder is rebased at its next join, as Stage 2 step 2 rebases any folder the zone has moved past: its own commits go onto the zone's newest commit, and the originals the reworked squash already carries are dropped.
   Any other folder open on the squash, one that is not a request folder of this zone, still holds the rework until it has joined or been removed.
   **A squash on integration is not changed until it publishes or is backed out** (ported from Dan 1.x ADR 0232,
   creator #5380; ADR 2028). Once G6 has merged a squash onto integration, a rework of it is refused, exit 5, with no
   commit made and no bookmark moved. The refusal names the landing that holds it and says to squash again once that
   landing publishes or the squash is backed out. A withdraw is refused already (step 6), and Wuji refuses a fold of a
   squash in a landing batch (§11, "Kong's fold", step 2). `approve` likewise refuses, exit 5, an approval at any
   other commit of a squash whose landed commit is still on integration, unless that commit's patch is the landed
   one's (step 4). A send-back is not refused: it drops the approval, and G8's re-read takes the member out (§8 step
   4). The work joined meanwhile stays on the zone. After the publish, §9 step 3 moves the zone, and that work goes up
   in its next squash. After a back-out, the squash is reworked as before. A changed squash under a landing that is
   already testing it throws away the landing's G7: at Dan 2.x, approved 08f27fe57 was replaced by b93d86058 while it
   was staged.
   A squash, a rework included, is refused while any commit it takes, the zone's tip included, is one jj marks as conflicted (the `conflicts()` revset over those commits), and while the tip's tree holds a `.jjconflict-*` path, which is how jj stores an unresolved conflict. The check comes before anything is made: a refused squash exits 2 having made no commit and moved no bookmark, since a squash made first could fold the conflicted commits into one that loses the tip's resolution (land, Orc-Codeteam-jj #25149). The refusal names each conflicted commit with its files to resolve. When the zone's tip is clean and only older commits stay conflicted, the refusal names the fold that clears them instead (§9 step 3). No gitignore hides those paths (Bob, 2026-12-01, creator #22242, from aimodel #21704: a zone move left about 4,000 such paths in training's tree, and nothing stopped a squash holding them).
   A zone whose joined change waits on another zone may keep that change back and squash the rest (§19).
2. Message Kong "ready for approval" with the squash's change ID.
3. **G5.** Kong reads the squash by its change ID, read-only, and checks whether it would merge onto integration. His first review is the whole review (Bob, 2026-11-18, creator #5182), made in one pass: he sends one full list. The finding graders run in the lead's Kong check, before the work reaches him, not in this review (Bob, 2026-11-19, catalog 92244b4).
   - Clean: his approval is recorded against the change ID and the squash's commit ID.
   - Code findings: back to the zone coordinator. Nothing lands. A security finding is the exception: it goes to the orchestrator, and the work it was found in carries on (rules, rule 12).
   - `send-back` leaves out findings tagged `Kind: security` or `Kind: comment` and prints how to file them after
     publish. If none remain, it refuses with exit 5, leaving the approval in place and recording no send-back or
     notification. Other findings in the same request are sent back normally.
   - **A published squash is not sent back.** A send-back of a squash already published (§8 step 4) is refused, exit 5: nothing is recorded and its approval stands. Origin is never rolled back (Stage 7 step 4), so a finding on published code is a fix-forward for its zone, as a published squash is never withdrawn (step 6). §8 step 4's hold of the approvals lock decides which side of the publish a send-back falls on (Kong, Orc-Codeteam-jj #24316 and #24401, from land).
   - A conflict with integration only in `Cargo.toml`, `Cargo.lock` and shared list files (§20 step 4) is not a finding and never sends the squash back. It is resolved at landing (§8 step 1).
   - **Dropping a send-back.** A sent-back round that does not stand is dropped with `codeteam-land sent-back-drop <change> --reason <why>`: `findings --open` stops listing it. G8's re-read (§8 step 4) is unchanged, so the squash still publishes only once Kong approves it again at its commit (land #19206, Orc-Codeteam-jj #19209).
   - **Review by fix-forward** (the manifest's `review = "fix-forward"`; unset, review sends back as above; Bob, 2026-11-27, creator #19449; fact 9edb131a). Kong sends no code finding back: he approves the squash and, once it is published (G8), files each code finding of his own as a fix-forward for the owning zone. **The publish files the squash message's lines itself** (creator's hotfix publish-files-fixforwards, 4c532f3af, from land #34713 and Orc-Dan #34754; runtime #34768; ADR 0157). Each `FIX-FORWARD:` line the lead returned in the squash message is filed by the publish that publishes that squash, on every v5.5 team, as a finding on the published change by `squash-fix-forward`:
     - **Once.** It is filed under the findings lock, and a line already filed for that change (the same line, or the same file and description) is not filed again.
     - **Its fields come from the line's head.** The owner is the zone the head names in brackets, `orc` included. Without one, the owner is the zone that owns the file the line names. The severity is the head's `sev 1`, `sev 2` or `sev 3`, and 3 when it names none. The kind is a finding kind the head names, and `other` when it names none. The finding is then routed like any other.
     - **A line it cannot file waits.** It waits in `<team>/squash-fix-forwards.json` and is tried again at each later publish until it is filed.
     - Kong no longer files those lines by hand.

     The zone queues each fix-forward as its next work order, ahead of features, boundary findings first. An interface flaw against the spec is filed as a boundary finding, severity 1, and Kong warns each calling zone not to build on that interface until it is fixed; the squash still lands. Only a merge conflict (G6), failing landing tests (G7) or a file outside the declared layout (G4 and G6, SPEC-repo-layout §3) stop such a squash. Kong still fixes his doc, comment and misfiled-test findings in the review, as below.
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

**Landing subject interface.** `dan.model.land_subject.land_subject(subject)` recognizes the entire subject in the form `land <change> (<zone>)` or `land <change> (<zone>/rwt-<request>)` and returns `(change, zone, request)`, with `None` for an absent request. It returns `None` for a non-matching subject. The change is nonempty and contains no whitespace; the zone is nonempty and contains no whitespace, slash or parentheses; the request is nonempty and contains no whitespace or parentheses.

**A landing is a batch** (Bob, 2026-11-17; rule 13). When Nagatha is free, she takes every squash Kong has approved that is waiting, as one batch, so the batch costs one integration test pass. A squash approved while a batch is landing waits for the next one, unless the batch's G7 has not started: then the orchestrator may add every approved squash that is waiting to it (`codeteam-land land-change --all`), under rule 13 (creator #20142, on Orc-Moot #18229). A squash the orchestrator holds (`codeteam-land land-hold <change> --because <reason>`, held with its whole set, §17) is not waiting until it is released (`land-hold <change> --release`), as the queue's hold is in SPEC v5.1:352 (S-108): no batch takes it, and a `land-change` naming it is refused. With one squash waiting, the batch is that squash and nothing below changes. A set (§17) lands whole in one batch, in its own order, and goes back whole, on a team whose history is `ccwuji` as on any (§17, "On ccwuji"). A hotfix (§22) is not a landing: it takes no place in a batch and waits for none.

**A squash that crosses no zone lands at once** (Bob, 2026-12-11, creator #31314 (3): the batch rule is about the cost of integration across zones, not about one zone's work or docs). A squash that is comment-only (step 5's test, docs-only included), or whose reach names no kit outside its own zone (step 2's rule, applied to its diff), is landed as soon as it is approved. A squash that is a member of a set is the exception: its READY follows §17 whether or not it crosses a zone, so it waits for its named partners or lands with its complete set (Coord-land #16120). Nagatha takes it with whatever else is approved and waiting, and waits for no squash that is about to be approved. It waits only for a landing already in flight (principle 4). The tool decides this from the squash's diff, never from a flag. Only a squash whose reach crosses zones may wait for one about to be approved, so that both share one G7 run (rule 13).

The patrol's unanswered-request policy uses the shared `dan.model.land_subject.land_subject` parser to recognize landing subjects and match their zone to the lane.

**Adding to a landed batch** (Coord-land #29985 and Orc-Codeteam-jj #29980, from Orc-Jin #29973). This covers the add that `land-change --all` makes before G7 starts:
- **Order.** Each added squash goes through G6 as step 1 says. It is merged onto integration after the members already landed, and the added squashes go in approval order among themselves. A landed member is never merged again, even when an added squash was approved before it (one G6 skipped earlier). A resolution that takes the later-approved squash's side (step 1) still goes by approval time, not by place in the merge.
- **Sets.** A set is added whole or not at all, in its own order (§17). A member that is not approved or is held keeps the whole set out of the add.
- **The docs stamp.** The add makes no second stamp. The landing's stamp (step 4) covers the published squashes owed on the batch's base, which has not moved since. The added squashes are owed only once they publish (step 4, "Each squash is stamped once"). An add makes the stamp only when the landing's own stamp failed.
- **When G7 has started.** The add is refused once the batch's G7 has started by any route. The tool sees that G7 started only from the mark `combined-tests-run` leaves, and a G7 run by hand leaves none. So after an add, the batch's verdict comes only from a G7 that `combined-tests-run` runs after the add, for the whole batch with the added squashes in its union (step 3). `land-verdict pass` is refused until then. No added squash publishes on a G7 that did not test it.
  - **A marker whose run is dead does not count** (Dan 1.x 8364a7a1f, ported by Coord-land #3189; ADR 2016).
    `combined-tests-run` records its pid and the process's start time beside the started mark. A mark whose combined-tests run
    is dead, has had its pid reused, or names no pid counts as absent, so it blocks neither an add nor a back-out. A
    finished run no longer blocks them either. `combined-tests-run` refuses to start while another live run holds the mark.
    `land-verdict` still reads the mark as recorded, so a stale result never publishes.

1. **G6, landing.** The script merges the batch's squashes onto integration in order: the order Kong approved them, except that a feature's children are ordered producers first by their recorded dependencies (`ccwko feature`), whatever their approval order (§17A item 4) (for each, `jj new integration <squash> --no-edit`, then `jj bookmark move integration --to <merge>`), and puts the integration folder on the result.
   - **The layout check** (SPEC-repo-layout §3; ADR 2010). Each merge is checked against integration's `layout.toml`. A squash that adds a file outside it is refused as a merge conflict is: it goes back to its zone, and the zone's coordinator gets one REQUEST naming the change, the paths, the rules and the allowed places, with "fix and squash again". The batch then goes on as it does after a merge conflict.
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
2. The script runs CodeGraph on the integration folder and lists the batch's changed functions and the kits that call them.
   - A changed file in no zone's scope reaches no kit, except a `Cargo.lock`, which reaches the kits holding the crates it changes; a contract file adds its consumers' kits. Bob, 2026-11-21 (D615, creator #8297): "integration tests only the changed kit and the kits that touch it, never every kit".
3. **G7, integration tests.** Nagatha runs the integration tests once, for the union of the batch's changed functions. No slow tests. Nothing else lands meanwhile.
   - **It waits in the build queue** (Bob, via creator #3605). G7's combined tests run under one `codeteam-slot --always` allocation, on the host that runs them, shared by Dan 1.x and 2.x. The time spent waiting is recorded apart from the run time. A tool nested inside holds that one allocation and never takes a second (zone SPEC, `bin/codeteam-slot`). When the slot ends with its own exit (7, 2 or 4, with its `ccdan slot:` line) and the tests never started, G7 does not run unqueued. The step's outcome is `QUEUE FAULT`, not a test failure: it is retried like an error, and no squash is sent back for it. A 7 whose line says the tests started and were stopped (the runner reaped the slot) is `QUEUE FAULT` too, with `started` in its record and `slot_stopped: true` on the step's result and its Stage 2 row. The slot never runs them twice itself. G7's run is tests, which a second run does not harm, so the step's retry runs them again (ADR 2018, amendment 1).
   - **A rerun tool fault is not a verdict.** If a combined-test rerun cannot establish which required test IDs ran,
     or its job or test record is broken or missing, landing does not attribute the fault to a squash or send one back.
     The landing remains waiting for a verdict and the tool fault is reported. An incomplete or faulted Jin recheck
     likewise remains unproven; unrun tests are not recorded as passes.
   - Fail: each failure is traced, by file and line, to the zone that owns the failing code, and only that zone's squash goes back to it, with the same change ID and the failures. Integration goes back to origin (`jj bookmark set integration -r <origin> --allow-backwards`), the script merges the rest of the batch again in the same order, and the rest lands through G8 (Bob: "the rest lands through G8"). When the failing step is a compile or check step, the rest runs that step once more before G8, since a blame by file can name the wrong squash and leave the cause in the batch; if it fails again, it is traced and sent back as above. Test steps are not rerun (Bob, 2026-11-27, via creator #20149, on Orc-Moot #13797: a develop that did not compile was published). On a team whose history is `ccwuji`, the rest runs G7 again in full (§11, "What a publish runs"). G9 tests the new origin commit as Stage 7 step 1 says: when a landing since the last passing run changed product code or a validation test.
   - **On a team that tests through ccjin** (creator #28865, REQUIRED; Orc-Codeteam-jj #28867; Coord-land #28999). At tessera, G7 sent parity's squash back for a failure in a tessera-server check that ccjin marked flaky, though the squash changed only test strings that binary never compiles. The next G7 then answered that check from the failed receipt without running it. Three rules hold for G7's ccjin checks, before any failure is traced:
     1. **A `flaky` check runs once more.** A check whose run ends `flaky` (SPEC-jin §9: a test failed, then passed on ccjin's own rerun), where flaky does not count for it, runs once more on the same tree with `ccjin run --fresh <check>` before the verdict. That run's verdict stands: `proven` is a pass, and `failed`, or `flaky` again, is a failure, traced as below. There is no third run.
     2. **A failed receipt answers no verdict.** A receipt that records `failed` or `broken`, or `flaky` where flaky does not count, never answers G7 or a run made for its verdict: G7 again after a send-back, the base run and the one-out runs (§11, "What a publish runs"). Such a check runs again with `ccjin run --fresh <check>`. A `proven` receipt still answers, as it does everywhere else.
     3. **A squash is blamed only inside the check's cover.** A squash goes back for a failing check only when a path its diff touches lies in that check's cover: the set ccjin hashes for the check's receipts (SPEC-jin §6, `ccjin run`), which for a check with no `covers` is the whole repository. A landing set is blamed when any member's diff touches the cover, and then goes back whole (§17; Coord-land #29034): the rule decides whether the landing set is blamed, not which of its members leave. This holds for every route in this step, whether by the zone that owns the failing code, by a missing item, or by a changed line on the path. A failure that leaves no squash to blame is traced to no squash, and goes to the base run as the last bullet of this step says (§11, "A G7 failure traced to no squash"). It is not a failure that names no place, which §11 files to orc.
   - **A failure that names a missing item** (Bob, 2026-12-02, creator #23750, confirming creator #23616: htao published a develop that did not compile). Some failures are a compile or import error naming an item that cannot be found, such as Rust's E0425, E0433, E0412 or E0599, or Python's `cannot import name <X>` or `has no attribute <X>`. For such a failure, that item's name is first matched against the lines each batch squash's diff removes (`jj diff -r <change>`), as a whole word. Each squash with a removed line holding the name goes back to its zone with the failure by file and line (two or more if two or more match), whichever zone owns the file that failed, and the rest lands through G8 as above. Only a failure that matches no squash is routed by the bullet above or the one below. The error names the item the batch took away, so the squash that removed it holds the cause even when the file that fails is another zone's and no changed line lies on its path. At htao, G7 failed with E0425 at `crates/cli/src/check/settle_rule.rs:46`, "cannot find function `run_clippy_with_config_files_as` in crate `engines`". The batch's only squash, engines', had removed that function. cli had no squash in the batch, so the path tracing found nothing and the squash was published.
   - A failure in code whose zone has no squash in the batch (Bob, 2026-11-17, creator #4702; V55-BATCH-1) is read from the record, never by re-running parts of the batch: "The history tells you which squash holds the diff that caused the problem; there is no reason to waste time on a binary search." The failing test's file and line and the functions on its path (the stack, plus CodeGraph's callees of the failing test) are matched against each batch squash's diff (`jj diff -r <change>`). Each squash whose changed lines lie on that path goes back to its zone with the failure by file and line, two or more if two or more do, and the rest land through G8 as above. If no squash's changed lines lie on the failing path, nothing goes back, the whole batch lands through G8 (rule 13: "the rest of the batch stands"), and a fix work order goes to the zone that owns the failing code. The fix is forward, as at G9 (Stage 7 step 4), because a cause off the path is possible: a data file, a manifest or a constant the test reads. On a team whose history is `ccwuji`, the failing checks then run on the base, and the batch publishes only when they fail there too; when they pass there, a run with one squash out at a time finds the squash to send back (§11, "What a publish runs").
   - This tracing is G7's. A recheck of a batch outside G7 routes its own failures as the landing tool records them (S-104).
   - On a team with `[land.docs]`, G7 runs on the integration folder after the `[land.docs] after` step (v5.1 §7) has rebuilt the published copies in its working copy, so G7 tests them as they will be. Integration and the recorded positions do not move, and land-verdict restores those paths. The base gets the rebuilt output with the next G8, as the docs stamp does (step 4, D307) (S-106).
4. **G8, publish.** Pass: move origin to integration (`jj bookmark move <origin> --from <expected> --to integration`), once for the batch. The move is refused if origin is not where the script last saw it; then integration goes back to origin and the batch lands again from step 1.
   - Before the move, under the landing lock and then §9's approvals lock, the script reads each member's review again. It holds the approvals lock from this read until origin has moved, a wait inside `ccwuji publish` for one of Wuji's locks included (§11, "A held Wuji lock"), and around nothing else: on a ccjin team, the read that integration is proven runs before the lock is taken, and a refusal's resets of integration run after it is released. So a send-back or a withdraw falls either before this read, and that member is not published, or after the move, and finds the squash published (§7 step 3; Kong, Orc-Codeteam-jj #24316). A member is not published when, since it landed, it was sent back (§7 step 3), withdrawn (§7 step 6), or approved at a new commit that reached it by a path other than the landing tool's, and it has not been approved again at the commit that landed. A rework is refused once the squash is on integration, as a withdraw is, and so is an approval at any other commit whose patch differs from the landed one's (§7 step 1; ADR 2028). This re-read stays as the backstop for a new commit made by any other path. While no approval names such a commit, the approval at the landed commit stands, so that commit, approved and tested at G7, publishes, and the new commit's work waits for Kong's review of the zone's next squash (§9 step 3's re-check). An approval at the new commit means the landed one no longer stands (tao #27457: a squash reworked and approved again after G6 landed it was published at its old commit; Coord-land #27611 and #27629). An approval re-recorded at a new commit whose `interdiff` against the landed commit is empty, as §7 step 4 keeps it, changes nothing: the landed commit is still the approved work, so it publishes (Coord-land #28677). A new commit with any other difference, Kong's recorded fix included, is approved work the landed commit does not hold, and the member is not published. This holds on either history. A single landing is refused with origin unmoved. In a batch, that member and its set partners (§17) leave, integration goes back to origin, its zone is told, and the rest land again from step 1 and go through G8 without a second G7 (on a team whose history is `ccwuji`, with a second G7: §11, "What a publish runs"). When none is left, or none lands again, the publish refuses (S-104).
   - **The push** (Bob, 2026-11-22, #9948). Where the team's base is `develop` and it has a Backporter, and its landing runs through ccwuji (milestone 7), G8 is plain `ccwuji publish`: it pushes the base to Wuji's origin, the local bare repository, which is not
     `heads_remote`, then moves the local base. The copy on GitHub comes from the next bullet's push to `heads_remote`. Nothing comes between the two, because no push of `develop` is ever held (§12, creator #7283), and only ccwuji pushes the branch its guard protects. Until a team's landing runs through ccwuji, its orchestrator pushes `develop` by hand after each G8; that hand push goes when the landing moves to ccwuji. `ccwuji publish --no-push` is for a repository whose published branch is itself the gated one, where a check must come between the publish and the push; that push then comes from the checker's own clone. The script runs it when the repository's git config `codeteam.publishPush` is `false`, which creator sets as part of the team's setup; unset, or any other value, means plain `ccwuji publish`. Moot set it until 12-09, and its `develop/1.1.x` on GitHub had not moved since 11-24, against the rule that no push of `develop` is held. Creator removed the setting, so moot's G8 is plain `ccwuji publish` (creator #29225, Orc-Moot #29215). A Backporter is untouched either way: it releases onto `main` from its own clone.
   - **The push to `heads_remote`, read back** (creator #15256, Orc #15259; ADR 2063). After `ccwuji publish` has
     moved the base, the script pushes the landed base commit to the team's `heads_remote` (the GitHub remote).
     Wuji's origin does not change. The script then reads the remote branch's hash back and compares it with the
     landed commit.
     - **A match is the publish's remote proof.** The publish record names the commit and the remote.
     - **A failed push, or a hash that does not match,** is shown on one line naming the remote, the branch and both
       hashes, and the push is tried again. A retry never retests, rebuilds or re-lands: the commit is already
       proven and published locally, and only the copy on the remote is late.
     - **`integration` is never pushed to GitHub.** Only the base goes to `heads_remote`.
     - **A zone push is read back the same way before its folder is cleaned up** (§30). A folder whose push is not
       yet confirmed on the remote is kept.
   - **The docs stamp** (`[land.docs] enabled`). G8 is v5.5's promote for v5.1 §7 (D307: "stamped once at promote from the levels landings recorded"), because the base moves here. After the move, the script makes one stamp, `docs-stamp-<hash>`, for every governed document owed a level since the last stamp. The levels come from the `Doc-Level` lines of the squashes published since then (read as `stated_stamp` reads them), else as v5.1 §7 judges them. Versions, dates and the `*_CHANGELOG.md` entries follow v5.1 §7. The first stamp after a gap catches up every squash published since the last one. The stamp is one of the tool's own cuts (step 6), so it skips review (R-25 item 1: by the tool's record and trailer). It reaches the base with the next G8, and a publish never waits for it (D307). A failed stamp is logged and tried again at the next G8 (Designer-CodeteamJJ, 2026-11-23, S-97, on Orc-Codeteam-jj #15149).
     - **On a team whose history is `ccwuji`** (Coord-land #26563), the stamp is made in the next landing instead. Wuji writes integration only inside a landing: `ccwuji commit-files` in the integration folder refuses when no landing is in flight (Wuji SPEC-cli 06, NotLanding). Once G6 has landed that batch, and before G7 (before G8 when step 5 skips G7), the script writes the stamp into the integration folder and commits it there with `ccwuji commit-files <paths> --message <text>`. No stamp folder is made and nothing is merged. So G7 tests the stamp with the batch, and the commit `ccwuji publish` pushes is still G7's tree plus its receipts (§11, "The evidence it records"). A back-out drops the stamp with the batch (Wuji SPEC-land 03), and a stamp dropped or failed is made again in the next landing.
       - **Each squash is stamped once** (D307; Coord-land #26735). The stamp's commit message ends with a `Docs-Stamp-Covers: <change IDs>` trailer, before `Made-By`, naming every squash it stamps. A squash that a covers trailer in the base's history names is not owed. So a stamp whose commit landed is not made again, even when recording the stamp afterwards failed. A stamp backed out with its batch is gone from that history, and its squashes are owed again.
5. **A comment-only squash skips G7** (Bob, 2026-11-13). The script decides this from the files, never from a flag. For each file the squash changes, it strips the comments from the squash's parent and from the squash, by the file's language, and compares what is left. A file in a language the script has no rule for is compared whole. If every file is identical after stripping, the squash is comment-only: after G6 it goes to G8 without step 3. In a batch, a comment-only squash adds no functions to step 3's union, and a batch of comment-only squashes skips step 3. A squash that changes only docs (`.md`) files is comment-only too, as in v5.4's docs-only landing, unless one of them is a `.md` file the code reads (the code exceptions below).
   - **This step's code exceptions.** These count as code, not comment, so a change to them means a normal landing: directive comments (a lint allow, a type-checker or formatter pragma, a shebang), Rust `///` and `//!` doc comments that contain code blocks (doc tests), Python docstrings on a team that runs doctests, Swift `///` doc comments with compiled snippets, and a `.md` file the code renders (in codeteam, the role texts under `roles/`: templates whose `{{name}}` slots need render-map entries, checked by render tests, so a change to one can break a test). On a team that runs no doctests, a Python file whose executable syntax tree, with its docstrings removed, is unchanged counts as comment-only (creator #20142, on Orc-Aimodel #18897). The list follows D412 (SPEC v5.4:61) with three differences: a new or deleted code file needs no entry, since the strip test above already finds it changed; the rendered `.md` file is added; and a Python docstring is code only where doctests run.
   - **Spec and rule `.md` files** (`docs/design/`, `rules/`) skip G7 like other docs: they are read as prose or copied by the install tool, and no test exercises their text, so G7 would prove nothing. A change to `.md` files only is a comment-only request (§4 step 5).
   - §4 step 5 uses these two lists and no other.
   - Kong's approval (G5) is still needed. The landing record says `comment-only: no build, no tests`. G9 tests the new origin commit like any other, under Stage 7 step 1's rule: when no landing since the last passing run changed product code or a validation test, no run starts, and the next run that does start covers this squash too.
6. **The landing tool's own cuts** (docs stamps, reverts). On a v5.5 team each is a jj change that the landing script merges onto integration itself, after G8. It skips review by the tool's record and its `Made-By: codeteam-land` trailer, and it reaches the base with the next G8. A v5.5 team has no git landing queue for them: that queue lands on `refs/heads/landing`, which G8 never moves to the base (Orc-Codeteam-jj, 2026-11-25, on land #18050). The docs stamp is built this way; reverts follow in a later land order. On a team whose history is `ccwuji`, a cut is instead a commit the landing script makes in the integration folder with `ccwuji commit-files`, inside a landing, as step 4 says of the stamp: Wuji moves integration only through its landing verbs (Wuji SPEC-land 06), so no folder is made for the cut and nothing is merged. A zone's work lands only as a squash, by this stage.

## 9. Stage 6: After a publish

**Who:** the landing script; Nagatha for step 6; the loop for step 9's restarts. **Where:** the shared repository.

**The moves hold no landing lock** (Bob, 2026-12-01, creator #22757 (c)). Steps 2 to 4 move zones and folders after the publish has released the landing lock, so the next landing never waits for the moves, and the moves never wait for a landing. The two meet on one zone only, under that zone's landing-hold lock, which each holds briefly: G6 for one squash's record write and merge (§8 step 1), and a move for one zone's re-read and rebase (step 3). On a team whose history is `ccwuji`, a move holds it across the one call that moves the zones (step 3).
- **One per zone.** Each zone has its own landing-hold lock in the team's folder. It is neither the landing lock nor the zone's ZIT lock.
- **Always the last lock taken.** Nothing else is taken while it is held, so it never waits on a lock that waits on it.
  The one exception is a move on a team whose history is `ccwuji` (step 3). While it holds one zone's landing-hold
  lock, it takes the next zones' ZIT locks, without waiting, and their landing-hold locks. G6 holds one landing-hold
  lock at a time and takes nothing under it, so no wait goes round in a circle.

For a squash that moved with its zone, re-checking that its approval still stands (§7 step 4) and saving it at the moved commit take the team's approvals lock (`approvals.lock` in the team's folder, `team.dir`), held only for those writes, and by G8 from its second read until origin has moved (§8 step 4). Every step that drops an approval, or writes a review record that G8's second read reads, takes the same lock: a send-back and the drop of one (`sent-back-drop`, §7 step 3), a withdraw (§7 step 6) and a failed landing (§8 step 3). So a re-check never crosses a drop, and a sent-back squash is never saved as approved and landed (Orc-Codeteam-jj #23088 and #23192, on Coord-land #23087 and #23191, from Kong's check). A hotfix's moves (§22 step 5) run the same way. A zone's move still waits for three things, as step 3 says:
- its own ZIT run;
- a squash of its own that a running landing holds;
- the zone's change lock, the short step lock that a squash, a fold, a withdraw, a restore, a docs landing, a ZIT
  folder step and a join hold while they write the zone's branch (land #15721; ADR 2066 amendment 1). A move that
  finds it held stays in the moves record and is tried at the next pass. It is not a wait on open folders.

It does not wait for its open request folders (step 3, "Open request folders").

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
     your code or code you call" (`bin/land_v55/publish_landing.py:81`) reaches a coordinator whose session is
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
3. Every other ZWT that is not running ZITs and has no squash in a running landing is moved onto the new origin (`jj rebase -s <first zone commit> -o <origin>`), whether or not request folders are open on it. Its next squash waits for G4 to pass again (Stage 3 step 5). A ZWT running ZITs is moved when they finish.
   - **Open request folders** (Bob, 2026-12-28, option (a) of zone-move-open-folders, creator #15690; ADR 2066). A clean zone moves after a publish even with request folders open. The move leaves each open folder untouched: its files, its saved commits and its unsaved work stay as they are, and no lead is interrupted. At the folder's next join, the join rebases the request's own commits onto the zone's current tip, as for any join behind its zone (Stage 2), and the request reruns only the checks that rebase reaches (rule 19 of the team rules). A real conflict between the request and the moved zone shows at that join, in that folder, where its lead resolves it (Stage 2 step 2). Nothing unlanded is dropped or rewritten by the move. This replaces the wait for open folders to join, which held a zone on the old base for as long as any one request stayed open.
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

   A joined request folder never holds its zone's move (Bob, 2026-11-23, creator #14925; it replaces Orc-Codeteam-jj's #14365, fact 21992ca0, and S-96). Its work is in the zone and no lead works in it, so it counts as joined, not open, while it waits for its zone landing (§30). The move leaves it where it is, and §30 removes it once a zone commit that holds its work lands. A move is refused only when a commit it would move is already one jj marks as conflicted (`conflicts()` over those commits), or when the zone's tree already holds a `.jjconflict-*` path (Bob, 2026-12-01, creator #22242, from aimodel #21704; the squash refuses the same, §7 step 1). Such a zone stays where it was, and its coordinator is told the files to resolve. Those conflicts are in the zone's own commits, so it resolves them as the bullet below says, and the tool moves the zone at its next pass once none is left. A commit that is clean before the move and would be conflicted on the new origin does not refuse it (creator #23908: aimodel's training and data stayed on the old base after a 12-02 publish, where no folder could reach the conflict to resolve it). The move goes ahead, jj records each conflict in the commit that holds it, and the coordinator is told that the zone moved onto the new origin, with each conflicted commit and its files. The message says which happened: moved with conflicts, or not moved and why. A zone moves with its request folders open, after a hotfix (§22 step 5) as after any publish.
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
7. **Findings with no squash to fold into** (Bob, 2026-11-21, creator #8294). The review after landing (step 6) finds things in code that has already landed. Its findings become work orders as follows, and no other way. (Kong's review of a team's v5.4 backlog at its move to v5.5 is gone with v5.4; ADR 2029.)
   - **Comment and doc findings** are never a work order each (D574; §7 step 3). That review has no squash to fold the fix into (S-81). So Kong cuts one docs-only work order per zone, his comment-integrity subagent fixes all of that zone's comment and doc findings in it, and Kong commits and joins it; the zone's next squash carries it with `--fixes` (S-83), since zone work lands only as the zone's squash (§8 step 6). A docs-only landing runs no build (§8 step 5). (Creator #20142 confirmed S-81 and S-83, on Orc #8806 and #9282.) A doc finding in a spec or rule `.md` (`docs/design/`, `rules/`) is the exception: it stays a fix-forward for the file's owner, as §7 step 3 says.
   - **Severity 3 code findings:** one fix-forward work order per zone per day holds all of that zone's severity 3 code findings from that day. It lands with `--fixes` for each finding it closes. Once every finding in that day's order has closed, a severity 3 finding that comes later the same day opens a second such order, since the landed one can take no more (creator #20142). A severity 3 finding is never sent to a zone as a fix-forward on its own.
   - **Severity 1 and 2 code findings** stay one fix-forward work order each.
8. **The live checkout follows the base.** On a team under §12's publisher step (codeteam-jj once it is on `develop`), it follows `main` instead: this step and step 9 run at each `codeteam publish`, on the commit `main` moved to, and not at G8 (§12, "The publisher's step is code", step 4). The team's live checkout (its manifest repository) is put on the published base, once per batch right after G8's move, when its working copy is clean: `jj new <base>` in a jj checkout, `git switch --detach <base>` in a git-only one. On a team whose history is `ccwuji` it is `git switch --detach <base>`, whatever `.jj` remains (§11 step 4 keeps `.jj` until step 8; Coord-land #27294). When the checkout holds `v2/bin/codeteam2` and the publish changed the loops' code, the codeteam2 loops running from it restart (kill, then ensure-loop with each loop's own manifest; no session ends): the team loops whose code changed, as R-8 has it (SPEC v5.2:95), decided by `bin/land_v55/core/validation/restart_targets.py`, which counts `bin/codeteam`, `bin/land_v55/session/` and `share/codeteam_launchd*` as loop code besides `v2/`. The runners and the build queue follow too, as SPEC v5.2:95 has them (S-53). When the checkout holds `bin/codeteam-land` and the publish changed the landing tool (`bin/codeteam-land`, `bin/land_v55/` and the `share/` modules it loads, as `bin/land_v55/core/validation/restart_targets.py` decides), every landing, recheck and validation runner whose program it is gets a restart request, on every team that runs it, wherever that team's manifest lives: the publishing team's runners and every other team's alike, each through a request in its own team's restart folder. Each restarts between jobs. Such a runner whose own manifest the publish changed (its team's `teams/<team>.toml` in that checkout) gets the same request even when the landing tool did not change: a runner reads its team from its manifest when it starts and keeps it until it restarts, and a change to a team's manifest is a change to that team (Orc-Codeteam-jj #23551, from land #23549: codeteam-jj's validation runner kept its team from before the ccjin switch after d28d248a published it). When it is codeteam's own checkout and the publish changed the build queue's code, the build queue's restart is requested. A publish that cannot tell what it changed (a first publish, or a diff it cannot read) owes every restart that applies. A dirty checkout stays where it is and gets one NOTE naming its paths. An unstaged LFS file, smudged or holding its committed pointer, whose pointer the base keeps, is not a change: it does not hold the checkout back, and its content stays; a base that changes that pointer still holds it back (S-102 and its addendum). A failure becomes a NOTE, never a stop. The call is in the v5.5 publish, not in Stage 7's promote, which never runs on a v5.5 team (land #18111, `workcrews/land/ledger/reports/promote-moves-questions.md`; the call site, fact 241f1bf2; the restart condition, Orc-Codeteam-jj #18131 and #18132 on land #18130).
   *At init.* `codeteam init` keeps a landing team's base checkout detached at the tip of its base, and its dry run
   says `would detach <repo> at the tip of <base>`; `codeteam status` shows no DETACHED line for it. A team that
   does not land keeps its checkout on the base. The Backporter pushes the base with an explicit refspec.
   On a new landing team with no docs seat, `init` appends one to the manifest (`agent = "docs"`, its name from `[seats]`, §24.3); when the manifest cannot be read or `seats` is not a table it adds none and says nothing, and the team runs without a docs seat until one is added. `init` rewrites each managed seat's launch script atomically; a seat whose model is refused gets a warning, keeps its old script, and the rest go on (runtime squash mtqxsxnr).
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
     - Settings are its `.claude/settings.json`, hooks and permissions included.
     - The MCP configuration is the MCP file the seat starts with.
     - Its environment is the manifest's `[env]` and what codeteam's launch script sets for the seat.
     - Each is compared by content, before the publish and after.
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

1. Each new origin commit is sent to alphaLLM (or the team's local validation tier), except when every landing since the last passing run changed neither product code nor a validation test: then no run starts. A change to other tests already ran them before it landed (its ZUTs at G1, its zone's ZITs at G4), and a docs change needs none (Bob, 2026-11-20, creator #7311, item 5: "already ran their own tests at Stage 2", in v5.4's numbering).
   - **One commit per run** (creator #25764 (2)). A run tests its one commit to its end. Nothing moves the validation clone while the run is going, and a newer origin commit waits for the run to end (step 2). On 12-07, tessera's develop moved the clone to 7b032cbf1 at 12:31, during the 694a388da run.
2. If 3 jobs are waiting, the 2 older ones are dropped and the newest is tested.
3. **G9.** Full build, then the tests between zones (every RIT) and the validation drive, run side by side. A zone's own tests (its ZUTs and ZITs) are not run again here: they ran at G1 and G4 before its squash landed (Bob, 2026-11-20, #7586: objective tatertot 6.3, `25-PLAN-test-economy-2026-11-20.md` decision 2 (b); rule 11: "A RIT should not have to run ZIT"). The validation runner's list holds this. On a team that tests through ccjin, G9 runs every check at levels `integration` and `validation`, and a receipt answers each unchanged one. Each level's run carries the team's environment for its own group (`CODETEAM_TEST_GROUP=integration` for the first, `validation` for the second), with the validation tier's `remote_env` on top. It runs no check at any other level, whether unit, zone or a level no gate here runs, fresh or not: such a check is its own gate's or its own runner's (SPEC-tatertot-stage5 §2, G9; creator #23909 (b)). A ccjin team whose validation tier is remote runs the tier's own suite there instead, holding no receipts, until G9 can bring receipts back from a remote host (SPEC-tatertot-stage5 §2, G9; creator #24040).
   - **It waits in the build queue** (Bob, via creator #3605). `validate-run` takes one `codeteam-slot --always` allocation on the host that runs G9: the local queue for a local tier, and for a remote tier the destination's own queue, through `ssh <host> 'codeteam-slot --always -- <command>'`. The time spent waiting is recorded apart from the run time. A tool nested inside holds that one allocation and never takes a second. When the slot ends with its own exit (7, 2 or 4, with its `ccdan slot:` line) and the run never started, G9 does not run unqueued. The step's outcome is `QUEUE FAULT` and the validation result is `queue fault`: it is retried like an error, files no finding, and step 4 does not start. A 7 whose line says the run started and was stopped is `queue fault` too, with `started` in its record and `slot_stopped: true` on the step's result and the validation row: an unfinished run is no finding (ADR 0088), and G9's tests are safe to run again, so it is retried the same way (ADR 2018, amendment 1). Each run prints its queued and ran seconds apart.
4. Fail: fix forward. `jj bisect run --range <last pass>..<failed>` names the squash that broke it, and a fix work order goes to its zone. Origin is never rolled back. Only a real failure (step 5) does this.
   - **A hang** goes instead to the zone that owns the step that was running when output stopped, since the log is the only evidence of what hung, with a NOTE to the zone of the squash the bisect named, since that squash may be what made the step hang.
   - **The bisect stays in its range** (creator #16005, from the Dan 1.x bug in Ting #42187). It names only a squash inside `<last pass>..<failed>`. When every probe of a commit before the failed one passes, it names the failed squash itself, with no confirm probe: the bisect starts only on a real failure, which step 5 has already rerun once, so a probe of that squash would prove nothing new (rule 10). When the range holds no squash, it names none and says so. It never blames a commit outside the range. A probe counts as bad only when it fails the same way as the failed run: a probe whose Make step fails for another reason (a build or setup error, a different failing test) is unusable, not bad, and is never read as a hang. A hang is a run whose output stopped (the hang rule's `HUNG`), never a Make failure.
   - **A package finding** stays with the zone of the squash the bisect names, with a NOTE to the zone that owns the package's path (creator #20142, on Coord-land #14850 and Orc #14902).
   - **A run that did not finish is no finding** (creator #25764 (1), a bug stopping tessera; Orc-Codeteam-jj #25784). Only a check that ran and failed is a finding. A run may end broken or capped, or with a check broken because ccjin found `covered code changed during the run`. That run files nothing for what did not finish, and nothing is bisected for it. It runs once more on the same commit. If the rerun ends the same way, creator gets one NOTE naming the commit and both logs. Such a run never counts as passed. A hang keeps its own route (above). Tessera's validation#31 and #32 were filed from such runs, and two coordinators spent turns on them.
   - **A check left unproven** (creator #27519, Coord-land #27531). On a team that tests through ccjin, a G9 run that ends with any integration or validation check still unproven has not finished for that check. It records the result `unproven`, naming those checks: not a pass, not a failure, and no finding. It runs once more on the same commit, as above. If the rerun leaves a check unproven again, creator gets the one NOTE, and the commit is not due again until origin moves. A level at which `ccjin status` lists no checks has nothing to prove and is not unproven. When the `ccjin status` read after the runs cannot be read, or reports a problem, no verdict was read at all: the run records `error`, as that read before the runs does, and is tried again as a run that could not run, with the receipts the runs made already kept (Coord-land #27650).
5. **Load failures are not findings** (Bob, 2026-11-20, creator #7311: "v5.5 must never loop the way codegraph did today"; on codeteam-jj and every v5.5 team). Before anything is filed for a failed test (`open_validation_finding`):
   - **History first.** If the test passed at an earlier validated commit and no landing since touched the test or the code it covers, it is a load failure: nothing is filed and no REQUEST is sent; it is appended to `land/load-failures.jsonl` with the test, the commit, the run's seconds and the load average.
   - **Else one rerun.** A failed test with no such history is run once more, alone, after the suite ends. Pass: a load failure, as above. Fail again: a real failure, filed as step 4 says.
   - **Bisect probes too.** A test that fails in one of step 4's bisect probes is sorted the same way, history first and then one rerun, before that probe counts as bad (creator #20142, on Orc #7609).
   - **Never a hold.** Load failures never hold a promote: a run whose only failures are load failures counts as passed.
   - **The third load failure** of a test sends its owning zone one request, the only one ever for that test: remove its dependence on time (rule 11: a test proves an outcome, never how fast), for example by waiting on the event rather than a clock. Later load failures of that test go only in the log.

## 11. Settings

**Switching the flow on** (runtime #33198, Orc-Dan #33202; ADR 0149). `[land] enabled = true`, the TOML boolean,
turns the landing on, and a landing team runs this flow. There is no other flow: v5.4 is gone, since no team runs it
(Orc #5770), and Dan keeps no path for an earlier version (Bob, 2026-12-24, via creator #5737; ADR 2029). The `[land]`
key `v55` is read no more, and creator takes it out of every running team's manifest in the same batch as the code. A
`[land]` table with no `enabled = true` has the landing off, and so does a manifest with no `[land]` table. The shared
reader is `dan.manifest.landing.land_v55`; land (`bin/land_v55/core/shared/team.py`) and runtime both call it.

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
- **A base checked out at publish.** The Wuji adapter maps the `checked-out` refusal to
  `PublishRefused.checked_out`, a tuple of the worktree paths in Wuji's answer. Its message gives a
  `git -C <path> switch --detach` step for each path and says to repeat; neither the local nor the remote base
  moves on this refusal. The fake excludes prunable worktrees from the paths. The Git adapter's detached checkout
  uses `git switch -q --detach`; the fake, like Git, keeps staged and unstaged changes when the switch succeeds.
- **A held Wuji lock** (moot #28018, creator's hotfix 40c680c9; shared #28097, Orc-Codeteam-jj #28099). A refusal
  because another operation holds one of Wuji's locks ran nothing. On Wuji 0.9.1 the op-log lock refuses so after
  Wuji's own wait of about 10 s (exit 5), and the folders and join locks refuse at once (exit 4). The landing script
  makes such a call again until the lock frees, with no deadline (SPEC-time-limits §1), and says once whose lock it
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
  The join is one of these, though Wuji SPEC-cli 01 lists it as an agent verb, because Stage 2 wraps it: G3's check
  and lock, and G1 again when the request moved (§5 steps 1 and 2). So the zone guard refuses those verbs to
  agents, and refuses `--actor` on any verb that writes, with one exception: `ccwuji resolve` keeps `--actor` in a
  folder whose Wuji record is of kind zone, where the coordinator settles a paused zone (§9 step 3; Coord-hooks
  #33204, creator #32839). `save`, `absorb`, and `resolve` in any other folder still refuse it.
  - **Every session, lane or staff** (Orc #8991, from hooks' Wuji inventory). "Agents" here means every session and
    its subagents: a lane's and a staff seat's alike. A staff seat runs `promote`, `back-out`, `squash`, `withdraw`
    and every other moving verb only through `codeteam-land`, as a lane does. The bullet below narrows the landing
    verbs further, to one seat.
  - **A Wuji folder record the guard cannot read** (Orc #8991). Every check that depends on Wuji reads the folder's
    record, `<gitdir>/wuji-folder.json`. A folder with no record is not a Wuji folder. If the record is there but
    cannot be read or parsed, the guard fails closed: a write in that folder is refused with one line naming the file
    and saying the folder needs cutting again. The end-of-turn snapshot reports that fault instead of skipping
    quietly. A read never turns snapshots, shell-write records or docs protection off without saying so.
    - **Every reader, not only the guard** (Coord-shared #9475, Kong). Dan's own reads of the record follow the same
      rule, shared's `wujiflow` coverage read (the folder's paths, for widening) included. A record that is there but
      is not valid JSON, has an unknown kind, a zone that is not a string, or a path list that is not a list of strings
      raises a fault naming the file. It is never read as no record, which would treat a Wuji folder as a plain one.
    - **The `.git` pointer** (zonetool #10721, Orc #10733, ADR 2043). The record is found through the folder's `.git`
      file, and that pointer follows the same rule. A folder is not a Wuji folder when it has no `.git`, its `.git` is
      a folder, its `.git` file's first line does not start `gitdir: `, or the git dir it names holds no
      `wuji-folder.json`. A `.git` file that is there but cannot be read or decoded raises a fault naming the file,
      as an unreadable record does. Shared's `dan.paths.record_path.record_path(files, folder)` locates the record;
      it returns no path for an empty `gitdir: ` path or a missing record and raises `WujiRecordFault` naming an
      unreadable or undecodable `.git` file. `dan.paths.record_name.RECORD_NAME` holds `wuji-folder.json`.
    - **The shared record parser.** `dan.paths.folder_record.folder_record(text)` parses the record's kind, zone,
      work-order paths, needed paths and base. Absent path lists are empty. An absent `base` is `None`; a present
      `base` must be a 40-character lowercase hexadecimal commit, otherwise the parser raises `ValueError`. The
      parser also raises `ValueError` for invalid or too-deep JSON, a non-object, an unknown kind, a non-string zone,
      or a path list that is not a list of strings.
  - **A team manifest the guard cannot read** (hooks' ff-director-fail-closed, Orc #9912; ADR 2049). A staff seat's
    rights come from the manifest: who is the Director, the designer, the docs seat, the integrator. When the team
    manifest is missing or cannot be read or parsed, the guard cannot tell them apart. So it fails closed for every
    staff session (`CODETEAM_SESSION` set, outside the full lane check) except the orchestrator's, which the guard
    knows from its zone without the manifest. The rule is an allow-list. `Read`, `Glob` and `Grep` pass, and so
    does the session's own task list (`TaskCreate`, `TaskUpdate`, `TaskList`, `TaskGet`), which writes nothing outside
    the session. Every other tool is refused with one line naming the manifest file and saying that team setup is
    creator's to fix: each write, each Bash command, `Agent` and `Task` (a subagent would meet the same refusals), and
    any tool the guard does not know (Orc #10161). The
    orchestrator stays open so it can send creator the request (its creator line names team codeteam's manifest,
    not this one). A manifest that cannot be read is never read as an empty table that grants the wider rights of
    an ordinary seat.
    **Option A: the team roots leave the protected set.** While the manifest cannot be read, the guard cannot find
    the team folder (`team_root` is None). So the team roots leave the protected set for every session: `team/roles`,
    `team/claude`, `team/v2`, `team/launch`, `team/HALTED` and `team/team.json`. Only the global roots stay refused:
    the install, the `~/.claude` files, `~/.config/herdr`, `~/.local/bin` and the rest.
    - The staff refusal above still closes every staff seat.
    - The orchestrator stays open.
    - A lane stays inside its own walls.
    - A session with no `CODETEAM_SESSION` (no seat of this team) gets the same answer as any other: no team roots,
      the global roots refused, and no staff refusal, since it is not a staff seat.

    This is the existing behaviour, accepted as it is. No new refusal is added unless a failure is shown (creator
    #14962, Coord-hooks #14954; ADR 2060). Repair and messaging stay open. A real write outside a seat's scope in
    this state goes to the orchestrator as a concrete case.
  - **Only the integrator lands and publishes** (Bob, 2026-12-10, via creator #30157, decision 2 of the Dan gap list;
    the charter's always-true 4; Orc-Codeteam-jj #30207). `ccwuji land`, `ccwuji publish` and `ccwuji publish-hotfix`
    are refused to every session but the integrator's: the manifest assistant whose agent is `integration-builder`.
    Its subagents are not exempt. The `codeteam-land` steps that run them (G6 to G8) are the integrator's too. The
    charter's two exceptions go through `codeteam-land` only, never the raw verbs:
    - the orchestrator's `land-change --all` before G7 starts (§8, "Adding to a landed batch");
    - the hotfix, for creator and the orchestrator (§22).
  - **The guard stops accidents and says what to do instead** (Bob, 2026-12-24, via creator #5879, confirming the
    guardrails approach; ADR 2033). The zone guard's refusals cover ordinary accidental actions: a write outside the
    walls, a verb that is the landing script's, a role's own protections, and the review and publication checks.
    They do not try to stop every way a determined agent could get around them. A hook session uses `CODETEAM_BIN`
    when set; otherwise its codeteam command falls back to `CT_HOME/v2/bin/codeteam2`. Shared's
    `dan.paths.codeteam2.CODETEAM2` provides the installed codeteam2 path: the install root joined with
    `v2/bin/codeteam2`. Not all consumers use this constant yet.
    - **Inline arguments.** A command's `VAR=value` prefixes are read only for what the walls need: where the
      command writes. A prefix is refused only when it makes a write land outside the walls, never for being there,
      and never for naming a program or tool folder outside them (`PATH=$PATH:/opt/homebrew/bin`).
      - **A program prefix passes,** even one that replaces a tool a target runs, such as `ZONE_TOOL=<path> make
        ...`. Swapping a tool on purpose is a deliberate act, not an accident (hooks #6659).
      - **A variable that names where commands write** is judged on every command it prefixes, whatever the command
        is: `TMPDIR`, `HOME`, `CARGO_TARGET_DIR` and the rest of the one list the guard keeps. The guard cannot tell
        which commands write through such a variable, so one pointing outside the walls is refused even before
        `git log`.
      - **A `$(mktemp -d)` value** with no path argument is read as a new folder inside the current `TMPDIR`. It
        passes when that `TMPDIR` is inside the walls or the seat's scratchpad, so `TMPDIR=$(mktemp -d) cargo test`
        is not refused. A `mktemp -d` given a path or template with a folder is judged by that path.
      - **Make command-line values.** In lane sessions an empty `ZONE_ROOT=` and a `DIR!=` assignment on make's
        command line are refused. A `ZONE_ROOT!=` assignment is refused unless it runs a plain `mktemp -d` without
        `$`; that case is judged as the folder `mktemp` makes. Relative `ZONE_ROOT` values are read from make's
        folder, including its `-C` option.
      - **Make's `DIR`** (hooks #8954, Orc #8958). In lane sessions `DIR` is judged as the folder it names, read as
        the guard reads any value: the variables it knows from the line are expanded. A `DIR` given by a command
        substitution the guard cannot read is refused, as `DIR!=` is. A `DIR` naming a variable the guard does not
        know is left to make, and the target and own-Makefile checks still apply to it.
    - **A virtualenv.** Activating one inside a folder the agent may use (`source .venv/bin/activate`,
      `. <folder>/.venv/bin/activate`) is never refused.
    - **What it cannot read.** The guard reads the command line, not the inside of a script file the command runs. A
      script's own steps are not judged, and the walls still bind the agent that wrote it.
    - **Reading a command line** (buildq #5913, runtime #5914, Orc #5916).
      - Quoted text is data. It is read as a command only when it is a shell's own script (`bash -c`, `sh -c`,
        `zsh -c`, `eval`, or `echo` or `printf` text piped into a shell, as in `echo '...' | sh`). So
        `python3 -c '... sys.argv[1] ...'`, a `codeteam2 say` message that quotes such a line, or an `echo` whose
        output goes to a file (`echo '...' >> <ledger file>`), is not judged for command words (hooks #7069). The file such an `echo` writes is judged as any write is.
      - For `codeteam say` and `codeteam2 say`, the inner-git reading judges the manifest, channel, sender, type and
        recipient arguments like another runner's arguments. After `--no-wake` words are dropped, it excludes the
        message body, beginning with the seventh argument, from that reading. Shell substitutions executed in the
        command line remain subject to the guard.
      - Inside quotes, `#` starts no comment, and an escaped character such as `\$` is just that character.
      - Only a word in command position is a command word. A `case` pattern such as `*/validation/*` is not one, and
        neither is an argument.
      - **Make at any command head** (hooks #8954, Orc #8958). Wherever `make` or `gmake` is the program of a command,
        after its `VAR=` prefixes and wrappers, the guard applies the full make checks: make's folder, `DIR`, the
        target and `ZONE_ROOT`. That holds for a command typed alone, one in a compound line or a substitution, and
        the program of a GNU `parallel` line, where each `{...}` placeholder counts as an input the guard cannot know.
        A `parallel` line running anything else keeps its package checks. The guard reads make's `-C` wherever it
        occurs in a short-option cluster, subject to an earlier option taking the rest as its value.
    - **Each refusal is actionable and short.** It says what to run instead, or names the setting that lifts it.
      - A line the guard cannot read is refused with one reason, naming the part it could not read.
      - A refusal never prints the walls or any lane's `owns` list, and never names a lane's folder when the command
        writes nothing.
      - A hint names only tools the session has.
    - **No waste check without recurrence.** A new refusal that only stops wasted work is added only when the waste
      has been seen to recur, and never as a blanket restriction.
  - **The roles that never edit run git read-only** (Bob, 2026-12-24, via creator #5799, on question
    read-only-git-guard; ADR 2032). Kong's check agent ran `git checkout --detach` in a request folder, and nothing
    stopped it.
    - **Who.** By default, six roles: `change-reviewer`, `spec-guard-check`, `preflight-checker`,
      `root-cause-investigator`, `test-scout` and `security-reviewer`. The guard names each one by its agent key, as
      herdr-core §10.8.2 names roles, whether it runs as a session or a subagent. The rule holds in every folder.
    - **What it allows.** Git reads: `status`, `log`, `diff`, `show`, `blame`, `rev-parse`, `ls-files`, `ls-tree`,
      `cat-file`, `describe`, `rev-list`, `shortlog`, `grep`, `merge-base`, `show-ref` and `for-each-ref`. The guard
      finds the verb after git's own options (`-C`, `-c`, `--git-dir`, `--work-tree`, `--no-pager`). The reads of
      ccwuji that every agent has stay allowed.
    - **What it refuses.** Every other git verb, before it runs. That includes `checkout` and `switch`, and any verb
      the list does not name, so the rule fails closed. A listed read is refused too when the line could write a
      file or run a program through it (hooks #5819, #6150). Ordinary settings on a read pass (ADR 2033).
      - **Options:** `--output` on any read (`diff`, `show` and `log` take it), `--exec-path=<folder>`, and `grep`'s
        `-O` or `--open-files-in-pager`.
      - **Config:** a git `-c`, `--config-env` or `GIT_CONFIG_PARAMETERS`/`GIT_CONFIG_KEY_<n>` setting whose key runs
        a program or names a file: `core.fsmonitor`, `core.sshCommand`, `core.hooksPath`, `diff.external`,
        `diff.<driver>.command` or `.textconv`, `filter.<driver>.clean`, `.smudge` or `.process` (a working-tree
        diff runs the clean filter), `gpg.program` and its per-format forms, `credential.helper` and its per-URL forms,
        `alias.*`, `include.path` and
        `includeIf.*`, and `core.pager` or `pager.*` set to anything but `cat`, `less` or empty. Any other key, such
        as `color.ui=never`, passes. `GIT_CONFIG`, `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM` name a whole config
        file, so they are refused.
      - **Environment:** `GIT_EXTERNAL_DIFF`, `GIT_EXEC_PATH`, `GIT_SSH`, `GIT_SSH_COMMAND`, `GIT_ASKPASS` and
        `GIT_INDEX_FILE`. `GIT_PAGER` and `PAGER` pass when set to `cat`, `less` or empty. A `GIT_TRACE*` variable
        passes when it is `1`, `2`, `true` or empty, and is refused when it names a file.
      - The guard judges what the command line shows. A variable name built while the command runs
        (`V=GIT_PAGER=x; export $V`) is a deliberate way around it and outside its scope (ADR 2033). So is a shell
        named through a variable (`$SHELL -c ...`), or one given an option the guard does not know, in a session where
        that shell's `-c` line is not otherwise judged.
      - The refusal names the role, the verb (or the option or variable) and the setting below.
    - **The setting.** The team manifest's `[zone_guard] read_only_git` is the list of agent keys the rule covers.
      When the key is absent, the list is the six roles above. A team takes a role off by leaving it out of the list,
      and adds one by naming it. An empty list turns the rule off for that team. Setting it is creator's, as team
      setup. A value that is not a list of strings leaves the default in force, and each refusal then says the key is
      malformed.
    - **Tests.** The guard's tests prove both modes for each of the six roles: by default, a read passes and a
      mutation is refused. With the role left out of a list, the mutation passes.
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
- **Review waits.** Land's read-only `review_waits(ports, team)` lists each zone squash at
  `refs/wuji/squash/<zone>` with no recorded approval at its current commit, including one approved only at an older
  commit. It returns records in zone order with `zone`, `change_id`, the guard seat as `reviewer`, and the squash
  commit's committer time in epoch seconds as `made_at`. Whether an approval was published does not affect the match.
- **Promotion results.** Alongside the existing Wuji evidence path, land records the events and result fields in
  `SPEC-promotion-client.md` §3 in `<team root>/results/<scope>.jsonl`. Result IDs have the result name followed by
  12 hexadecimal characters; `at` is UTC to the second. Each integration result also writes a `landed.log` row, named
  by its evidence. A combined integration test step fault counts as a `g7-passed` failure. On a non-Jin rerun with
  steps to run, the integration tip is read before the steps; a failed read stops the rerun. Recording these facts
  does not itself switch a promotion decision to the new client.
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

    **A selected-nothing failure goes to the base run too** (land's g7-selected-nothing, Orc #9898; ADR 2048). G7
    fails a reached zone that selected nothing while it holds a test file of the kind G7 asked of it: G7 built no step
    for it, or every step it ran ended `NO TESTS` (land's zone docs, the G7 integration steps, ported from Dan 1.x ADR
    0264 amendments 1 and 2). That failure names no squash's changed lines, so it is traced to no squash like any
    other, and its failing check on the base is that zone's G7 selection, planned from the same reach and run on the
    base commit. Item 2 applies when the base selects tests and they pass: the batch caused the empty selection (a
    moved test, a changed selector or manifest), and the squash whose removal brings the selection back goes back.
    Item 1 applies when the base selects nothing too: the gap was there before the batch, so the script records
    `g7-no-new-failure`, the batch publishes, and the fix order goes to the zone that owns the unselected tests. The
    failure is never judged on the tip alone. A gap the batch did not make is a missing test step, not a failing test,
    and only a failing test or a failing build stops work (Bob, METHOD-no-false-stops, 2026-12-18). It is still filed
    as a failure and never counted as a pass.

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
    G7 runs again and records its failures by step, and the verdict is given again. Like the rest of this list, this
    holds on a ccwuji team; jj's path is unchanged and goes with jj (step 7 of moving every team).

    **A comparison rerun that is a tool fault** (Dan 1.x ADR 0221, ported by land's jin-25897-fault-verdict; ADR
    2023). A rerun of a recorded G7 step is evidence only if it ran. It is a tool fault, not a result, when it does
    not parse (`sh -n` runs first), does not start, ends as a `BROKEN` step, or leaves its record missing or
    unreadable. A tool fault is blamed on no squash: `land-verdict` gives no fail and no pass, exits 5 with one fault
    line (§29), and holds nothing, backs nothing out and sends nothing back. The landing waits, and creator gets one
    NOTE. 2.x reruns each failed step whole, as recorded, and asks for no test IDs, so the faults are only these: 1.x's
    requested-ID and skipped-ID checks have nothing to read here and are not ported. The same holds for a Jin recheck. A Jin refusal or an unfinished
    run is unproven. It gives no rows, no findings and no passes, and a row it did not run is never counted as a pass.
    It runs at most twice per batch. Missing evidence never counts as a pass, and a broken tool never charges a zone.

    **Where these runs happen** (Coord-land #26569). In the integration folder, where G7 ran:
    - **The base run.** Where ccjin's receipts for the base commit answer every failing check, nothing runs and
      nothing is backed out. Only a `proven` receipt answers here (§8 step 3, rule 2). Otherwise the script backs the batch out (`ccwuji back-out`), which leaves integration
      and its folder on the base, and runs there each G7 step that failed. The failures compare by step: a G7 failure
      fails on the base too when the same recorded step fails in the base's run.
    - **Case 1.** A batch that was backed out lands again whole, in the same order, and its receipts are committed
      again. Its tree is the one G7 tested, so G7's record stands with no second run, as G1's does on an identical diff
      (§5 step 2). If the tree differs, G7 runs again. The script then records `g7-no-new-failure` for the commit
      `ccwuji publish` would push.
    - **Case 2, the one-out runs.** In landing order, the script lands the batch again less one squash (a set taken
      out whole, §17), reruns the steps that passed on the base, and backs out before the next. It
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
      way once the landing's G7 has started, since a back-out then would take the tree from under G7's run and its
      record. The script marks G7's start in the landing record. A mark whose run is dead or finished counts as
      absent (§8, "When G7 has started"), so it never blocks a back-out.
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
| G9 | Full build, RITs and validation | alphaLLM | its clone | fix forward |

A security finding never holds a gate (G1 to G9): it is recorded and fixed forward by a fix order in the owning zone (rule 12; Bob, 2026-11-17, creator #4573). G8 publishes to origin's base branch. In a tool repo that is `develop`, which is public once the Backporter makes the repo public, as it is, with no scrubbing; a leak into it gets a GitHub delete request (Bob, 2026-11-19, creator #6024 and #6034). The Backporter's move from `candidate` to `main` refuses a change that still carries an open security finding, and it is the only step that does: G8's move of `develop`, public or not, and any push of `develop` are never held for one (Bob, 2026-11-20, Q-develop-publish-gate (a), creator #7283: "main is stable and secure; develop is fast-moving develop with no promises and no social contract"; catalog rule 12).

**The publisher's step is code** (Bob, 2026-12-10, via creator #30157, decision 5 of the Dan charter gap list: "it needs a develop as do all teams; develop, main, candidate and request-worktrees"). On a team with the three branches of §25 step 2 (every team `init` sets up; codeteam-jj and our other running teams once creator switches them), G8 publishes `develop` and pushes it ("Integrate pushes to develop", Bob, 2026-12-11), G9 (`validate-run`) tests `develop`'s tip, and two commands the publisher (the team's Backporter) runs move the other two: `codeteam promote` moves `candidate`, and `codeteam publish` moves `main` (`ccdan promote` and `ccdan publish` once the program is renamed; Bob, 2026-12-11, creator #31212). They replace the single `release` this section named before, which was never built. A tool repo whose Backporter scrubs what goes onto `main` does it on `candidate`, between the two commands.
1. **`codeteam promote <manifest> <commit>`: develop to candidate.** `<commit>` is a `develop` commit whose G9 run passed: the charter's "the full build and the tests between zones then run once, and the publisher moves that commit to `main`". Any other is refused, naming the run it lacks. A hotfix is the one exception (step 6). It moves `candidate` to `<commit>`, fast-forward only, and pushes it to the team's remote. A `<commit>` that `candidate` is not an ancestor of is refused. A `<commit>` that `candidate` already holds moves and pushes nothing, so no release workflow runs again, and `promote` says so. It holds no security refusal: no move of `develop`'s work short of `main` is held for a finding (rule 12).
2. **`codeteam publish <manifest>`: candidate to main. The refusal.** It refuses, and moves nothing, while any security finding is open on a change in `main..candidate`: a squash G8 published, a hotfix (§22) or the landing tool's own cut. It names each finding (id, severity, file:line, owning zone). A finding fixed forward is closed by the fix's publish onto `develop`, so a later promote and publish that carry the fix go through.
3. **The move.** Otherwise `publish` moves `main` to `candidate`, fast-forward only, and pushes it to the team's remote. A `candidate` that `main` is not an ancestor of is refused. The repository's guard refuses any other move of `main` or `candidate` (creator sets it up at the switch; `init` sets it up on a new team). Neither command holds a gate from G1 to G9 or waits for a landing.
4. **The live checkout follows `main`** on such a team, not the base. §9 steps 8 and 9 (the checkout's move, the restarts and the rapid reload) run at each `publish`, on the commit `main` moved to, and not at G8. So what every team runs has passed G9 and carries no open security finding: the charter's `main`, "the branch other people use", and its always-true 6.
5. **When they run.** After each G9 pass on `develop`, the landing tool sends the publisher one REQUEST naming the commit, as §22 step 7 does for a hotfix, and does not wait for the promote or the publish.
6. **A hotfix** (§22) publishes onto `develop` as on any team, and the tool sends the publisher its REQUEST (§22 step 7). The publisher runs `codeteam promote <manifest> <hotfix commit> --hotfix`: in place of a G9 pass it takes the hotfix's own checks (§22 step 3, its `hotfix-tested` record). Then `codeteam publish`, whose security refusal stands. Since `candidate` and `main` move only forward, they also carry the work published before the hotfix, which G7 has tested.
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
   - **The Backporter's scope** (creator #22902, ADR 2088; Omega Moot CE 1.2.0 was blocked by the generic role
     text). The generated Backporter role states it plainly:
     - The downstream `candidate.yml` and `release.yml` it is assigned are its own work: it edits them within the
       assignment, in the authorized downstream checkout and only as its existing permissions allow. The grant
       covers no other workflow file. Checks, signing and release approvals stay as they are; an edit never removes
       or weakens one.
     - The generic process prohibition (the harness rule appendix) keeps Dan's own harness, gates and hooks out of
       scope. The assigned downstream workflows are the only exception; every other restriction stands.
     - "Run no watcher" concerns team mail only. Outside local-only test mode, to follow a release the Backporter
       monitors the assigned GitHub Actions run by its run ID until the first failure and until completion, without
       a log polling loop. After a handoff or restart it resumes that same run by ID and never dispatches the
       workflow again. In local-only test mode it observes no remote run and dispatches nothing.
     - Done when: the final rendered startup prompt, generic appendices included, reads this way with no line that
       contradicts it.
   - **Delivery ownership** (Bob via creator #23215 and #23218, ADR 2089). Role generation renders one
     `## Delivery ownership` section, the common text of creator/delivery-ownership-20261229.md plus the one duty
     line that matches the seat, into the Director, orchestrator, designer and Backporter roles only, once each:
     regenerating never adds a second copy, and every other role renders unchanged. Where it meets older role text:
     - "Run no watcher; when you are waiting, end your turn" stays. Yielding for team mail is allowed when the
       turn names who acts next and what restarts it (a reply, a handoff, a scheduled check or a run's completion
       notice).
     - A question for the user never stops the team: the seat names the option the team works on meanwhile, which
       is its resume path. "Never depend on the user returning" means exactly this.
     - The Backporter's "a refused tool call: one REQUEST to the orchestrator, then stop" stays; the REQUEST names
       the orchestrator as the next actor. Following an authorized Actions run to completion and reattaching by run
       ID is the watching the Backporter's scope above already allows. A candidate assignment never authorizes a
       stable publication.
     - The designer still routes and tracks no work orders; its ownership is the decision, returned to the
       implementer in an actionable form. When the implementer is not the orchestrator, the decision request names
       the implementer in `TO` as well as the orchestrator.
     - Holds, permissions, release limits and the earlier Backporter scope stay as they are. Dan infrastructure
       failures go to creator; the product's delivery stays the seat's. The Backporter sends its request to the
       orchestrator for referral to Creator, not to Creator directly. For a refused tool call, that same request
       carries the referral and the verbatim refusal; it sends no second request and stops.
     Done when: the four rendered roles carry the section once each, startup wording included, and the other roles
     render byte for byte as before. The role changes landed in squash `vvrlwulsuzsllsqyyxnnzwpurxlyrkry`.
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

     The publisher picks the number from what `main..<commit>` carries: any new feature moves the second number,
     and only fixes move the third.
     - **Where the version is read** (creator #32425). The version is the one in the repository's own package file
       at `<commit>`: the root `Cargo.toml` (`[workspace.package]` or `[package]` `version`), `package.json`,
       `pyproject.toml` or the Swift version file, whichever the repository has.
     - **The last release** is the highest `v<version>` tag reachable from `main`. The GitHub releases mirror the
       tags.

     `codeteam promote` refuses a `<commit>` (step 1: the `develop` commit it is asked to move `candidate` to) whose
     version is not one of the next numbers after the last release, and names that release and the numbers it
     allows. `codeteam publish` names the version it makes the release.
   - **The gate, when a team wants one: `[land] release_gate`.** Creator sets it, as team setup.
     - `"none"` is the default. The publisher runs `codeteam publish` once the candidate's pre-release has built and
       tested clean, and asks no one.
     - **"Tested clean"** means three things. G9 passed on the commit, which `promote` requires (step 1). The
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
   11; ADR 2009, which replaces ADR 0145's copy). CodeGraph is gone from every team (Bob, 2026-12-10), and Code Chi
   Ting is the code index. The CodeGraph rules below are history; their "stops happening once Tessera lands" does not
   apply to Ting.

   Land starts Ting indexing for its zone, request and integration folders. When the git common directory's
   parent has a `.ccting/ccting.db`, land registers the folder directly with Ting as an overlay over that clone,
   without a seed step. Otherwise it runs `ccting init -y` for the folder. A failed registration does not trigger
   `init`. Folder cuts and integration-folder preparation start this work detached; when the worktree's Git directory
   is known, output and the exit status go to its `ccting-index.log`. Before removing an indexed folder, land asks
   Ting to remove its project registration and then uninitialise the folder. These operations are best effort.

   Earlier, the **CodeGraph server spec** (`team-codegraph/SPEC-codegraph-server-2026-10-30.md`):
   - rule 3: an index always covers the whole repo of its worktree. v5.5 departs from it for zone folders, whose indexes cover the zone's sparse paths only; integration's folder is full, so its index follows rule 3;
   - rule 7: the hook sends a folder's queries to its own git root, so an RWT queries its own index, never its ZWT's;
   - rule 11: an RWT's first query copies in an index from a sibling (the nearest complete one, which may be the full integration index), and that copy is kept. That copy is a sibling's whole index, so it may cover paths outside the RWT's sparse set; that is allowed while CodeGraph is the code index, as our CodeGraph server build needs, and stops happening once Tessera lands (Bob, 2026-11-19, Q-rwt-seed-scope). The index is unregistered and deleted when the folder goes (Bob, 2026-11-19, creator #4873: each tree keeps its own seeded index; creator #5970: lazy seeding works).
4. **A version promoted twice** (§12 steps 1 and 8; Orc-Dan #32454). Open for Bob. A later `develop` commit
   promoted with the same unreleased version as the pre-release already on `candidate` would reuse that pre-release's
   tag. Until Bob says, the build decides in a `Chose:` line: `promote` either replaces the unpublished pre-release
   or refuses. Promoting the commit `candidate` already holds is settled in step 1: nothing moves.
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
7. Moot down: work that needs no decision goes on; work that touches a decided subject waits for the fact check, and Kong records the check as not run.

Sources: conversation with Bob, 2026-11-10; jj command reference and config documentation, release 0.47.1 (sections on workspace, sparse, squash, restore, rebase, run, bisect run, fix, absorb, interdiff, util gc, snapshot settings); moot's `.gitattributes`; measured disk use of `team-moot`.

## 16. The plan is the designer's; found work is the orchestrator's

Bob, 2026-11-18 (creator #5328; catalog 4731620): designers were drifting into found work and losing the plan.

1. The designer owns the plan: an ordered list of milestones set with Bob, each with a goal and a done condition the records can check. They are MOOT facts (§15): one per milestone, subject `milestone <team> <n>`, and one `current milestone <team>` naming the one in hand.
2. On every wake the designer reads the current milestone, checks it against the landing records (its work orders landed, open, bounced; `codeteam-land <m> queue`; `findings --open`) and chases what blocks it. It reports to Bob on the milestone only: done, in progress, blocked on whom, and the decisions it needs.
3. Only Bob changes the plan: the current milestone, its done condition or the order. A new idea goes to a `next review <team>` fact, brought to Bob when the milestone is done or when he asks.
4. The designer starts no work order or brief outside the current milestone.
5. The orchestrator owns found work: findings, fix-forwards, test moves, cleanups and small bugs. It handles them from the record, in lanes the milestone is not using, with milestone work orders always first. Only a truly new need goes to the designer, as one line; one that does not block the milestone waits on the `next review` list.
6. Designers, orchestrators and zone coordinators keep Claude Code's task list (TaskCreate, TaskUpdate, TaskList, TaskGet) as a working checklist that survives compaction (creator #5344; catalog e7b9c25). It is never the record: milestones stay MOOT facts and work orders the landing records, and those win on any disagreement.

## 17. Sets: changes that compile only together

Bob, 2026-11-22 (#8726 (c), Q-v55-cross-zone-change): "The v5.5 spec gains a way to land a set: G1 and G4 run on a squash merged with its named partners, and the set batches together." It is for a change that compiles only together with another zone's change, as when Tessera's Kit pin (root `Cargo.toml`) needed store's three lines and store's lines needed the pin. Each zone keeps its own walls: no squash carries another zone's files, except the generated files §18 lists.

**On ccwuji** (creator #29627, REQUIRED, from Orc-Aimodel #29619; Orc-Codeteam-jj #29629 and #29630; land's wave-b-sets-ccwuji). The steps below were written for jj. On a team whose history is `ccwuji`, they run under the same rules on the `--with` flag that Wuji gives `folder request`, `join`, `folder refresh` and `would-merge`, and on `folder release` (Wuji ADR 0047; ccwuji has no verb of its own for sets, Coord-land #29641). Where a step names a jj command, the call here takes its place:
- **Step 2, the cut.** `codeteam-land <manifest> wo-cut ... --with <zone>/<request>` runs `ccwuji folder request <zone> <request> <path> --paths <p>... --with <partner>...`. The folder is made on a merge of the zone's tip with each partner's side, and Wuji records the partners. A partner named by its request is that request's saved work while it is open, else its zone's tip (Wuji SPEC-join WO-join-6): step 3's partner side. A merge that conflicts is refused, exit 3, and nothing is made.
- **Step 3, the join.** `ccwuji join --with <partner>...`. With the zone and the partners unmoved, the zone takes only the request's own commits. When one has moved, the request is replayed onto a new merge, and G1 runs again there before the next join, as step 3 says. A partner that conflicts is refused, exit 3, with nothing moved. The join keeps step 3's lock order ("Locks"). Wuji's join moves only the request's branch and folder and the zone, never a partner's commits, so the bullets on a commit a rewrite has hidden and on other folders on the request's commits are jj's.
- **Step 4, G4.** `ccwuji folder refresh <zone folder> --with <partner zone>...` puts the zone folder on a merge of its zone's tip with each partner zone's tip, with their paths, for the run, and a plain refresh brings it back after it. A widen made for the run is narrowed after it, as for any G4 run (§11 step 4). The zone branch never takes partner content.
- **Step 5, the squash.** Each member makes its own squash, as before. G5's check that it would merge onto integration with its partners' squashes is `ccwuji would-merge <squash> --with <partner squash>...`, which merges each in the order given and names the first step that conflicts.
- **Step 6** is the landing's and does not change: the set landed whole in its order, held whole, and backed out whole (§8; §11, "To before a set").
- **Step 8, a member's open request when the set ends or drops it.** `ccwuji folder release <request folder>` saves the folder's unsaved work, then puts the request on its zone with no partners. A release that conflicts is refused, exit 3, and the request keeps its partners, so its join takes only its own commits onto the zone: step 8's "A request that cannot come off".
- A piece that needs a Wuji verb the installed ccwuji lacks keeps refusing, naming the gap, as before.
- **The floor.** These `--with` flags, and the `WUJI_FOLDERS_WAIT_SECS` setting the landing script uses to be refused at once on a held folders lock, need ccwuji 0.9.3. So shared raised `CCWUJI_MIN_VERSION` to 0.9.3 (shared rpmkxzqk; Kong #29666, Orc-Codeteam-jj #29667). The floor is now 0.9.4: the paused zone (§9 step 3, "A zone Wuji paused") needs 0.9.4's zone pause, and `ccwuji resolve --actor` in a zone folder. 0.9.3 is refused (shared's ccwuji-floor-094, #31233; Kong via shared #31485). §11 step 1's 0.9.0 stays as it is: it was the switch's condition.

1. **Naming a set.** The orchestrator names a set when it cuts the orders, or when a zone finds that its change compiles only with another zone's change: the zones (its members), the order in each, and the order the squashes land in. The landing records hold it. Each member's other members are its partners.
2. **Stage 1.** While the set is open, the RWT of any request in a member zone is made on a merge of its zone with each partner zone's newest commit (`jj workspace add <folder> -r <zone> -r <partner> …`), so the lead codes and runs G1 against the partners' changes. Each of the lead's commits holds only its own change: jj keeps a commit's own diff against its parents, never theirs. Once a join has put the folder on a new merge (step 3), that merge's partner sides are the ones step 3 reads.
3. **Stage 2.** The join drops the partners: `jj rebase -s <first request commit> -o <zone>` (not `-b`, which would carry a partner's commits onto the zone). The zone does not move yet: G1 runs again on a merge of the rebased request's last commit with each partner's side, and only when it passes does the zone move to the request's last commit, as §5 steps 2-3 do for any request.
   - **A partner's side** is the committed work of the partner's open request folder in the set, when there is one: the folder's last commit, read without snapshotting the folder. Otherwise it is the partner zone's newest commit. Bob, 2026-11-30 (creator #21754 (2)): "a member's G1 check after the join runs on all members' joined work, or the tool lets the second member join first, so a set whose members only compile together can pass". In HTao's set, engines' G1 on the merge failed on five literals that sat in cli's unjoined folder.
   - **What this allows.** Reading the partner's folder lets a member join before a partner whose unjoined work it needs, which is the second branch of that rule. The partner's own join then runs G1 against this member's zone, which holds the member's work by then.
   - **A partner fix made on its exit-3 merge.** A partner commit made on a merge with this request's own commits is left out of the partner's side, because it would bring the request's own commits back into the merge. Such a fix reaches this member's merge once the partner joins again, and that join's G1 runs against this member's zone.
   - **Read once per join.** The sides are read once per join, so the merge G1 is judged on and the folder's next merge name the same partner commits, even if a partner folder or zone moves meanwhile.
   - **A commit a rewrite has hidden** (Orc-Codeteam-jj #24950 (a), from mortar op e18049f7). Just before the join rebases the request, moves the zone's bookmark or makes the folder's next merge, it reads again each commit it read earlier for that step: the request's first and last commits and each partner's side. When a jj rewrite has hidden one since, such as a zone's move after a publish, the join refuses, exit 1, naming the change, the commit it read and its current commit. It has then rebased nothing, moved no bookmark, made no merge and saved no record; the next join reads the commits afresh. Given a hidden commit, `jj new` revives it and its change goes divergent: on mortar at 12:00 on 12-03, a set join's `jj new` revived `f1fb8147`, the squash of mortar's zone land, which the move had just rewritten.
   - **Other folders on the request's commits** (Coord-land #25855, from mortar's divergent change, Orc-Codeteam-jj #25700 and #25856). The rebase moves every descendant of the request's first commit. So a folder whose working copy sits on the request's commits moves with it, under its agent, such as a partner's folder on its exit-3 merge. Before the rebase, the join reads each such folder's working copy, which saves an unsaved edit into it, so the rebase carries the edit. After the rebase, it updates the folder (`jj workspace update-stale`), as §9 step 5 has the landing script do for any folder it moved. A folder the join cannot read or update is named on a line of its own. An edit made in that folder between the read and the update can still fork its working copy: the join takes no lock that sessions take.
   - **Locks.** The join holds the lock G3 takes (§5 step 1) of each zone it rewrites under for the whole join, waiting for each: its own zone, each member zone of its set and each partner its record names. It takes them in zone-name order. A running ZIT holds none of them, so a join never waits for a partner zone's ZIT run any more than for its own (§5 G3), and two partners' joins never wait on each other in a circle.
   - **A set changed mid-join.** When the set is named again, ended or renamed after the join chose its zones, the join exits 3 before it rewrites anything, and the next join reads the set afresh.
   - **A pass stands** when the partner commits that moved since it ran touch nothing in the member's reach (its zone's scope directories), as step 4's same-tree rule does for G4; a partner's join alone does not rerun it (creator #20142, on Orc-Moot #18465).
   - Joining takes the zone's own changes only.
4. **Stage 3, G4.** The ZITs run with the ZWT on a merge of the zone with each partner zone's newest commit (`jj new <zone> <partner> …`), with the partners' paths added to the sparse checkout for the run. The ZWT then goes back to the zone (`jj new <zone>`). The commits are read once and read again just before the merge is made; one a rewrite has hidden meanwhile refuses the run, exit 1, before any merge or test, as at the join (step 3). The pass is recorded against the partner commits it ran with and their trees; if a partner zone's tree changes before the squash is made, G4 runs again, as Stage 3 step 5 does after a new origin. A partner whose newest commit is new but whose tree is the same, as after its own squash, counts as unmoved (Bob, 2026-11-22, on Orc #10029): the same content gives the same result, so a rerun proves nothing new.
5. **Stage 4.** Each member makes its own squash from its own zone's changes (§7 step 1), and Kong approves each one by its change ID. G5's check that a squash would merge onto integration is made with its partners' squashes merged too. A member's approval waits for none of its partners, but Nagatha takes no member until every member is approved.
6. **Stage 5.** The set is one batch, or one part of a batch, landed in the set's order, with each member merged in turn (§8 step 1). In a batch it takes the place of its latest member's approval, since §8 step 1 merges in approval order and step 5 makes the set takeable only then. Because no member compiles alone, the set goes back whole:
   - G6 marks a member conflicted: each member goes back to its zone, integration stays where it was before the set, and the rest of the batch goes on.
   - G7 traces a failure to a member: each member goes back to its zone, with the failures by file and line sent to the zone that owns the failing code; the rest of the batch lands through G8, as §8 step 3 says.
   - **Who keeps an approval** (Coord-land #29761, with Kong). Going back whole takes the set out of the batch; it does not void every member's approval. A member the failure is traced to is sent back and loses its approval, as any squash does (§7 step 3). A member it is not traced to, such as a partner whose own diff touches none of a failing check's cover (§8 step 3), keeps its approval at its commit and waits, approved, for the set to come back, as a withdrawn member's partners do (step 7). Every route of the send-back does the same. If the rework changes the partner's own squash, that new commit needs Kong's approval as any edit does (§7 step 4).
7. **A withdrawn member** (§7 step 6) holds the others: they wait, approved, until the orchestrator names the set again or ends it. An ended set's squashes are reworked to land alone.
8. **When a set ends.** Naming a set records each member zone's last squash. The set ends only once every member has published a squash of its own since: one whose `Request:` line names the member's order, or one made after the naming. A member that joined a request before the naming, with no `Request:` line for it, holds the set open until its next squash publishes or the orchestrator ends the set (`codeteam-land set --end`). A set ended early would let a member land alone; one held open blocks nothing that `set --end` cannot release (S-107).
   - **A member's open request when the set ends or drops it** (land #24296, Orc-Codeteam-jj #24298 and #25149). Ending a set, or naming it again without a member's zone, first takes the work of each request of the released zones off its partner commits, held requests included. Its committed work goes onto the zone side of its merge, the zone commit that merge was made on, and an uncommitted edit on the partner merge goes with it. So its next join is a plain one and carries no partner's work onto the zone. Step 2 already requires it: each of the lead's commits holds only its own change.
     - **A request that cannot come off.** A request whose work is already conflicted is not moved. When its work, or an uncommitted edit, would conflict on the zone side, the conflicting part goes back onto its partner parents with its tree, and an edit on top of that work goes back with it. Either way the request keeps the set's name, one line names its work order and folder, and the set still ends or is named again.

## 17A. Features: one parent, independent child requests

Bob, 2026-12-29 (creator #19918 and #19919, approved for Dan 1.x and 2.x): one feature is one parent work order with
child zone requests. A producer passes its zone tests and publishes on its own; a consumer takes the finished producer
and finishes; only the parent waits for all its children. This section replaces §17's all-partner barrier for every
feature cut after it lands. A set named before then finishes under §17 (Orc #19923: codex-seat-2).

1. **The parent.** The orchestrator cuts one parent work order per feature (`codeteam-land <manifest> wo-cut`),
   holding no folder. Its children are one request per zone, each cut with `--parent <parent> --group <zone>` and,
   when it needs another child's change, `--depends-on <child>...` naming existing siblings: its producers. A
   dependency is directional; two children that each need the other are one change and belong in one zone's request,
   or are split along an interface so that one depends on the other. Since a dependency must name a sibling already
   cut, no cycle can be cut. A child may be withdrawn: it leaves the feature, and each consumer that named it names
   another producer or is withdrawn too. Land's commands are `wo-cut <parent>` and
   `wo-cut <child> --parent <parent> --group <zone> [--depends-on <child> ...]`. It refuses a second active child
   in the same zone. `wo-withdraw <child> --reason <reason>` marks a cut or joined child withdrawn and leaves its
   folder in place; its consumers continue to name it as unmet.
2. **The cut.** A child with no producers is cut on its zone's newest commit, as any request. A consumer is cut on a
   merge of its zone's newest commit with each producer's side, and only its producers: a producer's published squash
   when it has one, else its joined zone commit, else its open folder's last commit (§17 step 3's partner side, read
   once). A consumer may start against a producer's known interface before the producer has code; its lead codes to
   the interface named in the parent's brief and takes the producer's code at its next join.
   Before a consumer's join or rebase, a producer tip its zone no longer contains (the producer was squashed,
   published or rewritten since the cut) is replaced by that zone's current tip, and only the consumer's own patch is
   replayed onto it. The replay is checked for equivalence with the consumer's patch; when equivalent, the request's
   rule-19 results stand. A conflict left after that is real: it goes to the zone coordinator to resolve, and the
   request is never cut again for it (Designer-Dan #20636, Dan 1.2 §17 step 5, ADR 0293 am7; creator #66428).
3. **Each child goes its own way to its zone.** A child joins, passes its zone's tests, is published to its zone's
   remote and squashed and approved as any request (§5 to §7), and its folder is removed at once after its zone pass and the verified push to
   the zone's remote (`zone_remote`). That is when Dan closes the child's order (`ccwko close`); from then on the
   child counts as met for its consumers. A removal that fails still closes the order with `--clean-failed <error>`,
   and the order stays in `ccwko cleanup-pending` until Dan's retry succeeds and records `cleanup-resolved`. A joined child still awaiting its zone tests or its verified push is active work: it
   never blocks another lead's start, in its zone or any other (creator #19953). Once published, its owner removes its
   folder and other residue at once, without waiting for or blocking unrelated work. Its join, ZIT and squash run on its zone alone plus its producers' sides, never on
   another zone's unrelated work.
4. **The feature lands together** (creator #65689; Dan 1.x ADR 0293 amendment 3). Once `ccwko feature <parent>`
   answers `parent_ready: true`, the children's approved squashes land in one batch, or one part of a batch, producers
   before their consumers, with no parent squash. The order comes from the children's recorded dependencies, never
   from approval order: approval stays independent and holds nobody, and the batch reorders a consumer approved first
   (§8 step 1; Kong #20163). A child does not land on integration before then; its
   zone work, publication to its zone and cleanup do not wait. Landing stays one squash at a time per zone. Integration batching is unchanged (§8, rule 13; creator #19948): independent approved squashes,
   from separate work orders or features, merge in sequence and share one integration run. A feature adds no waiting
   on unrelated work and never delays a zone's publication or folder cleanup.
5. **What invalidates a pass.** A child's pass stands unless a producer's side it ran against has changed within the
   child's reach (its zone's scope directories, as §17 step 3's "A pass stands"). A change in any other zone, a docs
   change included, or in a child it does not need, invalidates nothing and reruns nothing (rule 10).
6. **Only the landing waits.** The feature's landing (step 4, the parent's `land` transition, promotion-client §3.1)
   is eligible only when `ccwko feature <parent>` answers `parent_ready: true`: every child closed with no unmet
   dependency. Nothing else waits for all children: no whole-zone reservation, no set lock, no ready-set wait.
7. **Dan owns** execution (cutting, ordering, joining and landing each child), input relevance (which producer
   changes reach a child, step 5) and cleanup retries (a folder removal or push that fails is retried by the landing
   script and reported, never left for a seat).
8. **What retires**, for features cut under this section: the set name and its partner pins at the join (a consumer's
   join reads only its producers), `tool-check --set` (replaced by the child's own tool-check on its producers'
   sides), `set --end` (the parent closes when its children publish), and the ready-set wait (only step 6's parent
   check waits).
9. **ccwkolib** (§9c with #941, on ccwkolib develop 5048ea8: compile and integration passed, creator #20064; for
   isolated checks only, no live cutover). The parent and its children are ccwko orders whose ids are the
   work order ids (promotion-client §3.1): `ccwko cut P`, then `ccwko cut B --parent P --group <zone>
   [--depends-on A]...`. `ccwko feature P --json` answers each child's `state`, `dependencies`, `unmet_dependencies`
   and `cleanup_pending`, and `parent_ready`. An empty `unmet_dependencies` is step 4's landing check; `parent_ready`
   is step 6's. A dependency naming no existing sibling is refused, exit 3, with nothing written; asking about an absent
   parent exits 4; a store fault exits 5; a parent with no children answers `parent_ready: false`, exit 0 (ccwkolib
   #917). ccwkolib amendment 2b252aee (#941, creator #19974): a withdrawn child stays visible; `parent_ready` needs at least
   one child not withdrawn and every such child closed with no unmet dependency; a withdrawn producer never satisfies
   a consumer. A dependency found after the cut is added with `ccwko add-dependency B --depends-on A --at T --actor X
   [--evidence E]`, once, on a child not yet closed or withdrawn, with no recut. Verified on 5048ea8 (creator #20097): a
   second cut of an existing child id exits 3, rule `record-exists`; a cut whose id differs from an existing one only
   in case (`CHILD` after `child`) exits 3, rule `id-clash` (creator #20096), and land treats both as a duplicate; a new dependency on a
   closed or withdrawn child exits 3, `transition-not-allowed`; repeating an existing edge, even after close or
   withdrawal, exits 0 unchanged with nothing written, so Dan may retry it. A refusal (exit 3) carries a `rule`; an absent order (exit 4) carries
   `error: not-found` and no rule; land maps on the exit and that field, never on message text. ccwko does not show which producer
   revision a child ran against: Dan records it in the child's tool-check and join records, and gives it to ccwko as
   the affected-input key with each result and at `evaluate --order B --revision K [--revision-of NAME=K2]`, so a
   change to a non-producer leaves the child's results current (step 5). ccwko holds the records and answers; Dan does
   the cutting, ordering, joining, landing, input relevance
   (step 5) and cleanup retries. Until the verified ccwko ships, land keeps the feature records in the team directory's
   `v55-features.json`. It derives unmet dependencies and parent readiness from the children, records producer
   revisions in child tool-check and join records, and records the parent's landing after all non-withdrawn children
   have landed. Land's `add-dependency <child> --depends-on <producer> --at <time> --actor <actor> [--evidence <text>]`
   adds a producer without recutting; repeating an existing edge leaves it unchanged.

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
   - **Check receipts** (Orc-Codeteam-jj #27678 item 2, land #27829; under Jin 2.0, SPEC-jin-2.0 §14, Bob 2026-12-13, and Kong via shared #34458, Orc-Dan #34461). Jin 2.0 keeps no receipt files in the tree: once a repository's recording has completed, its `validation/jin/` and every `.jin/` folder are deleted. So no file a request adds or changes under `validation/jin/` or `.jin/` passes G1. Each fails like any file outside the walls, so a file a script writes there by hand is caught (Orc-Wuji #27713). A file the request removes under `validation/jin/` passes G1 when two things hold. Its path has a receipt's shape: `validation/jin/<check>/`, then 16 lowercase hex digits and `.json` for a receipt, or `tests-`, 16 lowercase hex digits and `.txt` for a tests list. And `ccjin proven HEAD`, run in the request's folder, exits 0. Jin 2.0 has no receipt or status for one check, so the proven commit is the one thing the walls can ask. Any other exit, or no ccjin found, passes no removal. Land's G1 walls check (`g1_outside_walls`, through `jin_receipts_passing` and `dan.jin.removed_passing`) applies this rule. It replaces the Jin 1 rule. Under that rule, a receipt the request added passed when ccjin accepted its signature. A removal passed when the request's commit still held a receipt of the same check (land #27944; shared's receipts-same-check, Kong #31809). **Plan-check** judges only the request's saved commits, from its base to `HEAD`, and judges each commit on the paths it touches, not only the net change: every saved commit lands on the zone branch at the join (§5 step 3), so a path that a later commit renames or removes was still on the zone branch in between (creator #5425, Orc-Dan2x #5427). A request that strayed in an early commit is carried into a fresh folder as one commit. The base is the cut point, or, once a join has rebased the request, the point it was last rebased onto, so plan-check never lists another request's files (land's join-sets-record-base, land #33253); it does not check unsaved or untracked files (runtime's plan-check-saved-only, fb5237d9a; Orc-Dan #32141). Of those commits it judges only the ones whose `Wuji-Request` trailer names the request (`rwt-<wo>`), read through `ports.git.commit_requests(repo, revisions)`, which gives each commit in the range, oldest first, with its `Wuji-Request` values (the fake answers the same from its own log); a commit without it is another request's and is not judged. A candidate history with no such commit but with commits lacking it is refused, and the refusal lists those commits; with no commits at all there is nothing to judge (runtime squash mtqxsxnr). It calls no file under `validation/jin/` or `.jin/` outside the walls: those are ccjin's, and this rule is applied by G1 and the guard, not by plan-check (creator #32438, required on every team: a `ccjin run` in a request folder replaces receipts, so plan-check failed every request that ran Jin first; runtime's plan-check-jin-receipts, Orc-Dan #32463). This replaces plan-check's earlier sending of `.jin/` paths to the receipt check (Coord-runtime #29270, from Kong's severity 1 on plan-check-receipts-out). This bullet is for a team that tests through ccjin. On any other team no receipt passes, so a file under either path is a file outside the walls like any other.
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
   - the squash would merge onto integration cleanly (`share/codeteam_jj_would_merge.py` on a jj team,
     `ccwuji would-merge` on a team whose history is `ccwuji`), with a set member's partners merged too (§17 step 5). A conflict only in the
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
       (`bin/land_v55/core/interface_changes/`). Then the pairs move into the team's rule file, and the script goes;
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
   - **Layer direction.** `bin/land_v55/core/review/layer_violations.py` retires once each team's rule file carries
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
     the team's owner.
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
     - **An empty value is not a name** (Orc-Dan2x #2643). A `[seats]` key set to `""` reads as unset: `seat_name`
       gives the default and `seat_is_set` answers no, as for a missing key. Mail can't be sent to an empty name, so
       no seat is ever called `""`, and nothing that writes a manifest writes one.
     - **`seats` must be a table.** A manifest whose `seats` is present but not a table is refused: `seat_name` and
       every lookup through it fail with `[seats] is not a table`, and no default is given in its place (shared squash
       suummszm). A caller that can carry on without the name, such as `init` adding the docs seat (§9 step 8, "At init"), skips
       that step.
   - **Runtime:** seat displays, coordinator names in role and launch text, and question-writer authorization use
     the shared seat naming functions. With no configured orchestrator the runtime uses `Orchestrator`, and a lane's
     default coordinator is `Coordinator-<lane>`.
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
that Bob replaced with the three branches of step 2. The hourly copy became the mirror of step 3 (ADR 0131), and Bob
has since retired it (creator #8969; ADR 2045). Where this preamble and the steps below differ, the steps hold
(Orc-Dan #32599, runtime #32597).

1. **The installer.** Dan has an installer, `codeteam install` (`ccdan install` once the program is renamed), run
   once per machine before the first `init`. It asks the questions in steps 2 to 4 and records the answers in a file
   of its own, outside every team folder: `~/.codeteam/install.toml` (shared's choice, cab7be0b; Kong via Orc-Dan
   #31465). The file has two tables:
   - `[harness]`: one key per harness, holding that harness's answer. Today the one key is `claude_code`.
   - `[branches]`: `develop`, `candidate` and `main` (step 2).

   A `[mirror]` table left by an older installer is read no more (step 3).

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
   - **Making them.** `init` makes each branch the repository lacks, from the repository's current branch, and sets
     up the guard of §12 on `candidate` and `main`.
   - **The flow.** The flow is §12's "The publisher's step is code":
     - integration (G8) publishes to `develop` and pushes it;
     - `codeteam promote` pushes `develop` to `candidate`, and in a repository that ships builds, the push builds the
       signed pre-release that we install and test (§12 step 8);
     - `codeteam publish` pushes `candidate` to `main`, refusing open security findings, and makes that same
       pre-release the release.
   - **Running teams.** They keep their base. Creator gives each one `[branches]` when it switches it to the flow;
     until then `promote` and `publish` refuse on that team (§12 step 7).
3. **No hourly copy** (Bob retired the hourly git backups, creator #8969; ADR 2045). The loop no longer copies any
   branch to a remote, and nothing writes `refs/backup/*`. A zone's copy on GitHub is the one §30 makes: each landing
   is pushed to the ref §30 step 2 names on `[land] zone_remote` and read back, and a request's unique work is
   checkpointed there before its folder goes.
   - **The sweep stays.** Once an hour the loop runs the sweep of landed branches. It pushes nothing. It never
     deletes §30's `zone/2.x/<zone>`, `zone-replay/2.x/<zone>/*` or `checkpoint/2.x/<zone>/*` refs (creator #7989).
     It deletes a landed branch's GitHub copy too, as before, unless the team has `local_only = true`, which is now
     the one switch that keeps Dan from changing anything on `origin`.
   - **The audit** (`branch-audit` and the patrol) checks the zone's GitHub copy against §30's refs: the last landing
     §30 read back must be in the ref it names. Runtime's `zone_copies` obtains those checkpoints from shared's
     `dan.paths.landed_checkpoints` using the team's `land` folder. A local zone tip ahead of that is normal, since joins the ZIT has not
     yet passed are not pushed, and it is not listed. It never reads `refs/backup`, and never takes
     `origin refs/heads/zone/*` as a zone's copy: a `zone/<lane>` or `zone/orc` branch there is neither required nor
     listed. A `zone/<name>` branch there for a zone that is neither a lane nor orc is a stray copy, and it is listed
     under "on GitHub, not allowed", as any branch on GitHub that Bob's rule (2026-10-23) does not allow. With no
     `zone_remote` set it says so once, as §30 does. A git read that fails ends `branch-audit` with exit 2, naming
     the git command, and is never read as an empty answer.
     Shared's `dan.paths.landed_checkpoints.landed_checkpoints(files, land_folder)` reads `landed.log` through the
     supplied files port and returns the last valid `(ref, sha)` for each zone. It skips invalid JSON, non-object
     rows, and rows whose `landed`, `zone`, `ref` or `sha` is not a string. A later valid row replaces the earlier
     pair for that zone; results retain the order in which zones first appeared in valid rows. A missing log or a
     log with no valid rows yields an empty list.
   - **Old keys and commands.** `mirror_remote`, `mirror_min`, `backup` and `backup_min` are read no more, and the
     installer asks no mirror question. `mirror_remote = ""` no longer turns off the sweep's GitHub deletions; a team
     that set it to keep Dan off `origin` gets `local_only = true` from creator instead. `codeteam backup` and teardown's backup warning are gone, the v1
     `refs/heads` path included. `refs/backup/*` refs already on a remote stay where they are; nothing deletes them.
4. **Harness by harness.** The installer lists each agent harness on the machine that Dan would change: today,
   Claude Code, whose `~/.claude.json` trust entries `init` and `codeteam2 up` write. For each one it says what Dan
   would write there and asks yes or no. Both writers obey the answer. Init and the trust command include the team
   root alongside the launch folders in their per-folder approvals; they do not grant global trust.
   - **With no, nothing in that harness's files changes.** `init` and `codeteam2 up` write no trust entries. Each
     agent then stops at the harness's own trust prompt the first time it starts in a folder, and `init` prints the
     folders that will prompt.
   - **The same holds for every harness.** A harness Dan learns to drive later (Codex, Cursor or another) is added to
     the installer's list. Nothing in its files changes without the user's yes to that harness.
5. **The README.** The README's "What it needs and what it touches" block names the installer's questions and says
   what each answer does. It replaces the table of the defaults.

## 26. Docs follow what landed

Bob, 2026-12-11 (creator #31380, required, highest priority): "docs chase reality and don't block progress", and "any
re-test or re-check must defend that it prevents an unrecoverable error" (§1 principle 7). The docs are written after
a squash lands, from what landed, by one docs seat per repository. No code waits for them unless the team asks for that
at promote or publish (step 5).

1. **The docs queue.** Each repository has one queue, `<team root>/land/docs-queue.jsonl`, one line per job. G8 adds
   one job per squash it published, in landing order. A job names the squash's change ID, its commit, and the request orders it carries. A
   hotfix (§22) adds a job the same way. The docs seat's own commits (step 3), and the landing tool's own cuts (§8
   step 6), add none.
   - **A published squash is found from the landing records, never from a squash ref** (ported from Dan 1.x ADR
     0233; ADR 2027). After a publish the zone's squash ref (`refs/wuji/squash/<zone>`) moves to the next squash or
     is cleared, so a change ID resolved through it later names the wrong commit or none. Every step after G8 that
     needs a published squash's commit takes it from the persisted records: the docs job's own `commit`, or else the
     published row that names the change ID. That covers the docs job, the docs review, an ADR's status line and
     `codeteam-land show <change>`, whoever runs it.
     - A change a squash ref still names resolves through the ref, as before. A change no squash ref names is looked
       up in the published rows. The fallback sits in the landing tool's `show` command, since the history layer
       under it cannot read the landing records.
     - `show` prints the row's `landed` commit (the member's own merge on integration) as its diff against its first
       parent, which is that change alone. It never prints the row's `commit`, the base tip a whole batch shares.
     - The match is exact, on the whole change ID; a prefix matches nothing, because a prefix can name two published
       rows. The review-after commands keep their prefix lookup (zone SPEC), since they take a typed key. Rows that
       agree on `landed` count as one. When the records give no commit, or more than one, the step refuses, exit 5,
       naming the change ID and each commit found, and writes nothing.
     - `show --since-approval` on a published change refuses, exit 5, with one line naming the change
       (`published; no approval diff`). The approved form prints only what changed since approval, and a published
       change has no squash ref to diff against.
2. **The docs seat.** One seat per repository, named by the key `docs` in the manifest's `[seats]` (§24.3), takes jobs
   first come, first served. The loop starts the seat for each job that waits, one job at a time.
   The loop does not close a job when the seat's turn ends: it keeps the job in flight until the queue shows the seat has closed it with `docs-done` (step 3). A queue or store read error is logged and leaves the job in flight for a later tick.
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
     - **A job closes only through that `docs-done`** (creator #5380 and #5452). The seat's turn ending closes
       nothing, and neither does the loop seeing the job ready. If the loop cannot read the queue file, the job or
       its store row, the job stays open and the loop says why. A read error never counts as done, so no job is
       marked done for docs that were never written.
     - **A job that needs no docs change** closes with `docs-done` alone. It makes no commit and runs no
       `docs-land`, since `docs-land` has nothing to land. Its folder is cleaned (§28) and retired (Orc #6660, docs
       job 125).
     - **A closed job's folder goes once its work is on the remote** (creator #9446; land's ff-docs-done-cleanup;
       ADR 2047). Each `docs-done`, and the publish of a direct docs follow-up, walks every closed docs job whose
       folder is still on disk. A folder goes only when three things hold:
       - zone/orc's newest passing ZIT holds the docs commit;
       - that tested commit is pushed to the remote and read back, as §30 step 2 does for any request;
       - the folder has no uncommitted change.

       Then any unique work is checkpointed first, the folder is cleaned (§28) and removed, and the record is
       retired. The request branch is left for ccwuji's drop. Otherwise the folder stays with one kept line naming
       why, and the next `docs-done` tries again.

       The shared `LandingDocs` port records a docs-land note with the team root, squash, optional job ID and work
       order; `record_docs_landed` records the squash and commit and returns the landed row's ID. `docs_folders`
       returns `{wo, squash, commit}` for noted squashes that landed and whose job is absent or no greater than the
       highest done job, excluding unlanded squashes and jobs above that point. The scheduler's `DocsQueue` port also
       exposes the four-argument docs-land note. The in-memory `MemoryLandingDocs` supports these operations and
       queue append and completion; it does not implement `pending_docs_jobs` or `docs_next`.
     - Exit 5: refused. The folder is not a staff-as-orc cut, or there is nothing to land, or the rule refused the
       squash. A squash is refused when a commit is not `docs: follow squash …`, or it is not comment-only, or it
       does not merge onto integration cleanly; that squash is withdrawn (`ccwuji withdraw orc --only <wo>`).
     - Exit 1: a ccwuji, git or value error.
     - On exit 5 or 1 the seat sends the orchestrator a BLOCKED request with the output and stops (runtime's
       `Chose:` line).
     - This replaces the interim flow, used until Wuji's `squash --only` shipped (land #31841; Kong #31940). Under
       it, the seat joined its folder into the orc zone, and its docs commits went up in the orchestrator's next orc
       squash under Kong's approval.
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

## 27. Words people read

Bob, 2026-12-23, through creator (dan-2x #2697, #2698, #2722): reports, command output and status use descriptive
words, not numbered shorthand.
1. **Name the action.** Everything Dan writes for a person to read names the action, never a gate or stage number.
   That covers reports, mail, transcripts, status lines, dashboards, command help, command output, errors and next
   steps, and the prompts and role text Dan generates. ZUT (zone unit tests) and ZIT (zone integration tests) stay.
2. **The names.** The gates of §12, in its order, are named request tests, change review, join, zone integration
   tests, approval, landing, combined integration tests, publication and validation run. A stage is named by its
   section heading (§4 to §10): request, join, zone integration tests, approval, landing and combined integration
   tests, after publication, validation run. Zone integration tests and combined integration tests are never both
   called "integration tests", and review, landing and publication are named apart.
   The zone guard's shell-write undo message names the request tests' walls check when a committed outside-walls
   change remains in HEAD: that check will refuse it before the request joins. If the after-call check is skipped
   because the folder no longer names a request of the lane, or HEAD or the request base moved during the call, its
   message says the request tests still judge every path the request lands. The stored log kinds do not change.
3. **An update stands on its own.** A report, message or status line names the change, what ran, the result, what
   is blocked and who acts next, so a reader who saw nothing before it can act on it.
4. **Commands.** A command whose name carries a number gets a descriptive name (`g7-run` becomes
   `combined-tests-run`). The old spelling is not kept as an alias, and the command's current callers move to the new
   name in the same batch (Bob, 2026-12-24, via creator #5737: no backward compatibility; ADR 2029). A reader-facing table
   that Dan writes holds no numbered label. The generated integrator role uses `combined-tests-run` and names the
   combined integration test output; generated zone and reviewer roles likewise name actions rather than gates.
5. **What does not change.** What each gate checks, its order and its exit codes; machine-read formats (JSON keys,
   record fields, file names, exit codes); and history: landed commits, old reports, ADRs and earlier specs keep the
   words they were written with. This spec's own sections use the numbers until each is next edited for another
   reason; §12's table pairs each with its action.
6. **One fix for both Dans** (creator #2738). Dan 1.x makes the wording fix in its own `lib/dan`, and Dan 2.x ports
   it. Dan 2.x builds only the output that 1.x does not have.

## 28. Clean before new work

Bob, 2026-12-23 (creator #43321 to Dan 1.x, top priority; ported to Dan 2.x by creator #2738): "Dan must enforce
removing build artifacts, and block new work until earlier landed work is clean. Every folder in this project has a
Makefile with "make clean" for exactly this. (1) When a request joins, lands or is retired, Dan runs "make clean" in
its folder (and in its workcrews copies), then removes the folder. (2) A gate: before Dan cuts a new request, starts a
lead, or lets a team land, it checks that the team's earlier landed, joined and retired requests are clean, meaning no
folder left and no build output (target, cargo-target, .build, DerivedData, node_modules, __pycache__ and so on). If
any isn't, Dan refuses with the list of dirty folders and the make clean command to fix them. No override except an
explicit "kept on purpose" ledger line, which patrol reports daily. (3) Zone folders run make clean after each zit and
G7 run. (4) Patrol reports disk use per team."

This section is Dan 1.x's SPEC v5.5 §29 (its ADRs 0182, 0183, 0186 and 0188), carried over in the same words except
where Dan 2.x differs. A dirty earlier folder stops new work until it is cleaned or kept on purpose.

1. **The clean command is `make clean`** (Bob, 2026-12-24, via creator #6198 and #6200: "At completion run make
   clean always, then separately make tingclean"). `zone/zone.mk`, which every worktree of every team reads through
   `MAKEFILES`, defines `clean` when the repository has no root Makefile of its own. A repository that has one keeps
   its own `clean`, which is the "make clean" of Bob's 2026-12-23 order, and `zone.mk` adds none, so the two never
   clash. `make zone-clean` is the same removal under Dan's own name, and step 5 and the code that must reach Dan's
   removal whatever the repository defines use it.
   - A request folder that is not its own work tree top gets no make run: the clean is refused, the folder is kept and its record names the refusal. Each kept folder gets one kept line. Every clean make land starts runs with `MAKEFILES` and `CODETEAM_HOME` removed from its environment.
   - **`make tingclean` is a separate target.** It removes only the disposable Ting files of this checkout. `clean`
     never calls it and it never calls `clean`, directly or indirectly, so each leaves the other's files intact. Bob's
     order runs it at completion after `make clean` until recursive Ting is verified. Creator #6498 has suspended
     every automatic Ting deletion, so until creator lifts that, nothing automatic calls it and it runs only by hand.
   - Dan's `clean` and `zone-clean` run `zone-tool clean-build`. It removes the build output named in one list,
     kept once in shared, at any depth: `target`, `cargo-target`, `.build`, `DerivedData`, `node_modules` and
     `__pycache__`. It does not descend into `.git`, symlinks, nested checkouts or a matched output folder.
   - A folder with one of those names that holds a git-tracked file is source, not build output. `make zone-clean`
     keeps it, and step 3's check does not list it. Both read one predicate, kept once in shared beside the list
     (house design rule 1), so the gate never waits on a folder that the clean keeps. The clean lists tracked paths
     case-insensitively and literally, without inheriting Git's pathspec-mode environment variables.
   - It works only under its own resolved zone or request root. An empty `ZONE_ROOT` is refused, as is a failed Git
     listing of any matched folder; all listings are checked before anything is removed. On any doubt it refuses
     before removing anything.
   - It prints the bytes it freed.
2. **On zone landing and retirement** (§30). When a request's zone landing is read back from the remote, or its work
   order is retired, Dan runs `make clean` in its folder and in its `wo/<zone>/agent-*` copies, then removes the
   folder and everything else of the request on disk (§30 step 3). A join removes nothing (§5 step 4). A
   clean that fails keeps the folder and is reported, and the step records that clean ran, with its exit.
   - **A lead's agent copy** (`wo/<zone>/agent-<id>`) is cleaned and removed only when three things hold: no process
     has its working folder there, it has no unsaved files, and every commit in it is carried. Otherwise it is kept,
     and the step names it. No record links a copy to its request, so a kept copy does not hold the gate in step 3.
   - Every path that removes a folder finds it by exact zone and request identity (`zone:wo`, or a name unique across
     the team). On any ambiguity it refuses before touching anything, naming the candidates.
3. **The gate.** Three steps first ask shared's dirty-folders check:
   - `wo-cut` and the landing (`land-change`);
   - a request lead's start, which the hooks refuse.

   The check lists each of the team's requests that have landed on the remote (§30) or been retired, whose folder is
   still on disk or holds build output. A request that has joined and waits for its zone landing is not listed. A folder with a kept-on-purpose line (step 4) is left out. While the list is not empty, the step
   refuses, naming each folder and the command that cleans it.
   - **Presence is the test.** Step 2 removes such a folder, so one still on disk is listed for being there, whatever
     it holds. The check looks for build output only directly under the folder and under its named package roots, so
     it stays inside the hook's time budget. `make zone-clean` is what removes build output at any depth (step 1).
   - **An unreadable record** is a tool fault: it neither passes unseen nor stops work by itself. The check writes one
     fault line naming the record, and its NOTE goes to the record's owner. It then looks at the disk: a request
     folder there that no readable record accounts for is listed, with the reason `unreadable-record`, and is cleaned
     or kept as any other. When no such folder is on disk, nothing is listed for it.
4. **Kept on purpose.** The only override is one line per folder, in the ledger file of the seat that keeps it: the
   zone coordinator's `.ledger.md`, or the orchestrator's for zone `orc`. The line reads
   `kept: <folder path> <YYYY-MM-DD> <reason>`. Shared's check reads these lines. Removing the line ends the keep.
5. **Zone folders.** A zone folder runs `make zone-clean` after each zone integration test run (§6) and each combined
   integration test run (§8).
6. **Patrol.** Each day, patrol lists every kept-on-purpose line, with its date. Disk use per team, item (4) of Bob's
   order, is a separate order (creator #2738) and is not part of this section.
7. **What stays.** A publication cleans nothing (ADR 0039; SPEC-build-output-clean §2). The idle clean of open
   folders stays as SPEC-build-output-clean §4 gives it.
8. **One build for both Dans.** Dan 1.x builds this first, and Dan 2.x ports its code rather than building its own.
   §30 is the exception: Bob asked each version to correct its own design and implementation now (creator #7646).

## 29. Lock waits and tool faults

Coord-land #2864, porting Dan 1.x's zone folder restore (creator #2821). Dan 1.x's SPEC v5.5 §28 ("Only a failing
test or a failing build stops work") governs these waits there. This section brings over only the two parts that the
port needs: the lock-wait row of its step 3 and its step 5. The rest of that section is not part of Dan 2.x.

1. **A lock wait never ends, and says when it is long.**
   - A wait for a lock in Dan's tools is never killed, and never gives up while the lock is held. That is what "with
     no deadline" means wherever this spec says it of a lock wait.
   - The team's lock-wait deadline is `[land] lock_wait_deadline_s`, in seconds, 1800 (30 min) by default. Once a
     wait passes it, the wait writes one tool-fault line (step 2) naming the lock's holder at that moment, and goes on
     waiting. A wait that ends sooner writes none. A wait that ends on a successful try at or past the deadline still
     writes its one line, naming the last holder it saw.
   - The zone folder restore after a zone integration test run (§6 step 4) uses it first. Dan 2.x's other lock waits
     take it up as Dan 1.x ports them, each to the same rule.
2. **Every tool fault is logged once.**
   - One shared log for all the code-chi tools, `~/.local/state/code-chi/tool-faults.log`, takes one line per fault:
     the time, the tool, its version, the reason, the folder and the minutes lost.
   - The shared writer is `dan.failures.append_fault`; `format_fault_line` and `parse_fault_line` encode and read
     JSON lines as `dan.model.fault_record.FaultRecord`. `dan.paths.fault_log.fault_log_path` gives the log path, and
     `dan.failures.tool_owner` maps known tool names to their owners. Appends use a lock and mode `0600`.
   - A tool that writes its own line is not logged again by its caller.
   - A tool fault is never a test result. It neither passes nor fails a run, and it sends nothing back to a zone.

## 30. A request ends on the remote

Bob, 2026-12-25, via creator #7646: "Bob's explicit lifecycle supersedes all prior retention instructions. Unit pass
makes immediate zone landing the priority. Any obstacle to landing is priority one. Run zone tests, push the passing
zone commit to GitHub, verify remote SHA, then immediately close and remove ALL local work-order data including
checkout, private caches, indexes, build output and scratch. No set-aside, no local backup, no waiting for
integration. ccjin evidence belongs in the zone database only. No reopening or reusing landed folders. All further
edits are new work orders cut from the zone. Preserve unique unlanded work. No force pushes. Correct the design AND
implementation in your version now. No early folder removal at join. No per-request folder retained for evidence.
Demonstrate ordering, failed land/push recovery and zero residue on disk. Report owner and result. Coordinate
version-specific zone namespaces for shared GitHub dan.git. After replays use fresh immutable checkpoint refs for
conflicting tips pending canonical naming decision, never overwrite history." Bob then clarified it, through
creator #7669: "The ZONE accumulates work for later integration. Unit pass -> immediately commit into zone -> zone
tests pass -> push zone to GitHub and read back SHA -> immediately close and remove checkout and all local work-order
data. NEVER wait for broader integration or grouping." And through creator #7676: "each zone stands alone, including
in monorepos. Merge to zone is the completed work. … No other zone, grouping, squash or integration wait." This
section uses that exact sequence. It replaces the removal at join (§5 step 4) and every earlier rule that kept a
folder, a copy or a record on disk for later. Creator then gave the replay names, in #7989: "Use (b) preserve
canonical history and already verified checkpoint. Future replays use fresh zone-replay/2.x/<zone>/<published-base-SHA>
per publication with subsequent fast-forward updates. Read back exact tested SHA. No force or remote deletion. No live
cutover." ADR 2040 records it.

1. **The order.** Each request goes through these steps in this order, and nothing of it is removed before the last:
   1. Its unit tests pass (G1) and it joins its zone (§5). Landing it in its zone is then the priority, and the
      orchestrator treats anything in its way as the first thing to clear.
   2. The zone's tests start on the zone commit that holds it as soon as it joins (§6, G4). They never wait for
      more joins, for another zone, for a squash or for integration: each zone stands alone, in a monorepo too.
   3. The passing zone commit is pushed to the team's remote (step 2), and the remote's SHA for that ref is read back.
      When it equals the commit, every request the commit holds has landed in its zone. Nothing waits for the
      squash, its review or integration (§7, §8).
   4. Then all of the request's local data is removed at once (step 3).

   `zit <zone>` exits 7 when the push or its read-back fails, with nothing removed. A set run lands nothing. A pass
   whose folder restore is refused still lands, then exits 5; a failed landing takes precedence.
2. **The remote and its names.**
   - **The remote** is the git remote the manifest names in `[land] zone_remote`, set by creator as team setup. It is
     the team's GitHub repository. Until creator sets it, no request lands in its zone: each joined folder stays, and
     the step reports the missing setting once to the orchestrator.
   - **Names carry the version** (creator #7676). Dan 1.x and Dan 2.x push to one GitHub repository,
     `codedaptive/dan`, and Dan 2.x's zone refs are `zone/2.x/<zone>` there. A local origin does not count as the
     remote: a push to it lands nothing.
   - **No push is ever forced, and no remote ref is deleted** (creator #7989). A push moves a ref only forward, and
     the SHA read back must be the exact commit the zone's tests passed on. Dan tries the canonical zone ref first,
     then the replay ref for the first merge base with the base branch, then a fresh checkpoint. Which ref takes the push:
     - **Between publications,** the zone's landings fast-forward `zone/2.x/<zone>`.
     - **After a publication** moves the zone onto the new `develop-2.x` (§9 step 3), the zone's next tip no longer
       descends from what the remote holds. `zone/2.x/<zone>` and every checkpoint already read back stay where they
       are. The zone's first landing after that publication is pushed to a new ref,
       `zone-replay/2.x/<zone>/<published base SHA>`, where the SHA is the full `develop-2.x` commit the zone was
       moved onto, and each later landing until the next publication fast-forwards that same ref. Each publication
       starts a fresh replay ref.
     - **Any other non-fast-forward,** such as a fold or a replay within one publication, is pushed to a new ref,
       `checkpoint/2.x/<zone>/<UTC time as yyyymmddThhmmssZ>-<first 12 characters of its SHA>`, which nothing ever
       moves.

     Whichever ref takes it, that push, read back equal, is the landing.
3. **What is removed, and what is left.**
   - **Removed:** the request's folder and its `wo/<zone>/agent-*` copies, after `make clean` (§28 step 1); its build
     output, scratch, private caches and indexes, its folder's Ting overlay included; and its local request branch.
     The overlay goes with the folder, by Dan's removal: no seat runs `ccting uninit` or `make tingclean` for it by
     hand (creator #6581).
   - **Not kept:** nothing is set aside, and no local backup or per-request evidence folder is made. On a team that
     tests through Jin, proof records live only in Jin's existing store: one machine-local database per repository,
     which every zone of it shares (creator #8468). Bob's "zone database" is that store. Dan makes no store of its
     own, and writes no evidence into a work order or its folder.
   - **Left:** the request's `landed.log` row, naming landed, zone, commit, ref and SHA. Its work-order record and
     tool-check rows are removed. The agent copies removed are the zone's clean, contained `agent-*` requests.
   - **No residue:** a scan of the team's folders after the removal finds nothing else of the request.
4. **No folder is used again.** A landed request's folder is never reopened, reused or kept. Every later edit,
   including the fix for a failed zone test (§6 step 3), is a new work order cut from the zone.
5. **When a step fails.**
   - **The zone's tests fail.** Nothing is pushed. The joined requests' folders stay, and they are removed once a
     later zone commit that holds their work passes and lands (step 1).
   - **The push or its read-back fails** (the network, authentication, a refusal other than a non-fast-forward, or a
     SHA that differs). Nothing is removed. The step reports git's line to the orchestrator, and to creator when the
     cause is setup, and the zone's next pass pushes again. A non-fast-forward goes to the ref step 2 names for it.
   - **While the remote key is unset,** a joined folder or a fold's fix folder is kept. An unjoined folder whose work
     the local zone holds is removed; unique work is checkpointed before `make clean`.
   - **Unique work that never landed is kept on the remote.** A folder retired without landing (closed, withdrawn,
     or given up with `--drop`, §5 step 4) whose commits the remote does not hold has them pushed to a checkpoint ref
     and read back before the folder is removed. When the remote cannot be reached, the folder stays and is reported.
6. **The proof.** One end-to-end test at the program, on a scratch repository with a scratch bare remote, shows:
   - nothing is removed before the read-back (the order of step 1);
   - a failed push leaves the folder, and a later push lands it;
   - after a publication, the landing goes to a fresh `zone-replay` ref and the next landing fast-forwards it; any
     other non-fast-forward goes to a new checkpoint ref; no ref is forced, moved back or deleted;
   - after the landing, no residue of the request is left.

   The lane that owns the landing tool reports the test's owner and result, which the orchestrator sends on to creator
   (Bob: "Report owner and result").
