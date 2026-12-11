# Tatertot Stage 5: Tensile takes the test record (the mechanics)

Designer-CodeteamJJ, 2026-11-22, for Bob's #10293 (plan `~/dev_docs/forge-design/27-PLAN-tools-in-use-2026-11-22.md`,
section 4.3).

Sources:
- **The items, and what each is done by:** objective tatertot's Stage 5
  (`~/dev_docs/forge-design/12-OBJECTIVE-tatertot.md`, "Stage 5").
- **What Tensile does:** its own spec (`~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md`, cited as "Tensile §n").
- **What ccjin's first release does,** where it differs from that spec: Designer-Tensile's map
  (`team-tensile/design/Designer-Tensile/ledger/reports/M3-test-record-to-tn-map.md`, cited as "map row n" or
  "map note X"; read against tensile `develop` 46bb0026).
- **The gates:** branch flow v5.5 (`SPEC-branch-flow-v5.5.md`, cited as "v5.5 §n").

This file rules only what those leave open:
- which check runs at each gate;
- where each gate's receipts are written;
- how they reach the published commit;
- what each record carries.

**When.** Stage 5 starts once `ccjin` is released and installed here, after milestone 16 (Bob, 2026-11-24; plan
`~/dev_docs/forge-design/charters/PLAN-finish-jin-2026-11-25.md`, step 4).

**Done when** (the plan, step 4): one team's landing has run a whole day on `ccjin` with no `zone-tool test` call, and
a G9 run has answered unchanged checks from receipts.

**Order of teams.**
1. A throwaway team, by push-up.
2. tensile, once its `jin.toml` files declare its unit, zone and integration checks.
3. mortar.
4. tao.

Each change to a gate is proven the way the objective says.

**Nothing here holds a publish.** At G8 the landing asks `ccjin proven`, records the answer and publishes. An integration or
validation check left unproven runs at G9 (section 2, G9; section 3). A unit or zone check runs at its own gate. Bob, 2026-11-19: "Never hold, refuse or send back work on a rule alone".

Section 7 lists what the two maps answered and what is still to be built.

## 1. The checks a team declares

**Levels.** A team's check files declare one level for each kind of test in rule 11:

| Level | Kind of test |
|---|---|
| `unit` | the ZUTs |
| `zone` | the ZITs |
| `integration` | the RITs |
| `validation` | the drive |

A check of kind `command` at level `unit` holds the type check. So "type-check first" (5.1) is a check like any other.

**The level a test group runs** (Orc-Codeteam-jj #23709, from creator #23706 and Orc-Tessera #23626). zone-tool's
test runs (`make zone-test-one`, `make zone-test`, and the proven reading of `job submit`) still name a test group
(`GROUP`, `CODETEAM_TEST_GROUP`). zone-tool turns that group into a ccjin level:
- `unit` is level `unit`, and `validation` is level `validation`.
- `integration` depends on what the run's target selects:
  - a target that selects a check at level `zone` runs its zone checks, the ZITs;
  - a target that selects none at `zone` runs its level `integration` checks, the RITs. Tessera's cross-zone test
    folders, `crates/tessera/tests/<lane>/`, are this case;
  - a target that selects checks at both levels runs only its ZITs. RITs are run by the landing check (rule 11),
    once for each batch at G7, not in a lane's test run;
  - a target that selects neither has no check to run (SPEC-build-job-exit §3 item 4).
- The target's checks are the ones its selector names, in the two forms below. For an owns lane at its zone or the
  root, those are its `jin_checks.zone` ids, else its `jin_checks.integration` ids. For a folder zone's own path,
  they are the zone's own checks at that level (below). Any other folder or file runs as one command check,
  `ccjin run -- <command>`, under the run's group. The command is the team's test-one command for a file, or its test
  command for a folder. Only that file's or folder's tests run, and ccjin keeps the run's receipt. No check is
  selected by what it covers. Under ccjin 0.4.0, selecting by cover made one file of `zone/tests/integration` run two
  whole suites, stopped at 33 minutes (creator #23716, Orc-Codeteam-jj #23718).
- A run narrowed by `PYTEST_ARGS`, `SWIFT_TEST_ARGS` or `CARGO_TEST_ARGS` also runs as one command check, with each
  narrowing it sets written into its command as `NAME=value`. ccjin keys a receipt on the command, so a narrowed
  run's receipt never answers the whole run, nor the whole run's a narrowed one (Kong #24288, from Orc-Moot #23746:
  on moot, a narrowed `make zone-test-one` ran the whole check, past 30 minutes).
- The gates name their levels themselves (section 2): G4 runs level `zone`, and G7 runs level `integration`, whatever
  a group says.

**How a gate selects a zone's checks.** In ccjin 0.3.0, `ccjin run <path>` selects the checks whose check file sits at
or under that path, not by what a check covers (map note P), so a changed file's path selects nothing and exits 2.
ccjin 0.4.0 selects a path by what the checks cover instead, so there a zone's path also selects other zones' checks.
So the zone gates (G1, G3, G4) never name a changed file, and name a folder zone's checks by id (below). G7's integration run is the one gate that selects by the
changed files, as "Which integration checks run" below says. What the zone gates name depends on the team's zones, in
one of two forms.

| Zones | Check files | Checks named | "The zone's `<level>` checks" in section 2 means |
|---|---|---|---|
| **Folder zones:** each zone has a folder of its own (tensile) | One `jin.toml` per zone, in the zone's folder, with that zone's unit, zone and integration checks. The top one holds only the root's (the orc zone's) | as the team likes | the zone's own checks at that level (below), named by id: `ccjin run <id> <id> …`. A sparse zone folder sees only its own zone's check file and the root's |
| **Owns zones:** zones are `owns` lists over one folder (codeteam-jj: every lane at `path = "."`) | One `jin.toml` at the top, with every zone's checks | as the team likes; each id is unique | the ids the lane lists for that level in the manifest (below), named in full: `ccjin run <id> <id> …`. Never a path: with every zone at `.`, any path selects every zone's checks |

**A folder zone's own checks** (Orc-Codeteam-jj #23713, from creator #23707 and Orc-Moot #23698):
- **Which checks.** A folder zone's checks at a level are the checks of that level declared in the check files at or
  under the zone's path. Checks under the path of another zone nested inside it are not the zone's. So the root's
  checks (the orc zone's) are those of the top `jin.toml`, and of any check file under no lane's path.
- **Never chosen by cover.** Another zone's check can cover this zone's files, since a downstream zone's checks cover
  what it depends on. A selection by cover takes those in as well. On moot under ccjin 0.4.0,
  `ccjin status packages/kits/CorpusKit --level zone` selected 24 zone checks across 14 zones, and not CorpusKit's own
  3. Running other zones' checks breaks rule 11 (a ZIT stays inside its zone) and the 30-minute cap.
- **How a gate names them.** A zone gate never passes a folder zone's path to ccjin. It reads the zone's checks from
  the zone's own check files and names them by id.
- **No check at a level.** A zone has no check at a level when its own check files declare none there. G4 passes such
  a zone with `no zone tests` only when it also holds no integration test file (section 2).

Land builds G4's selection (`g4-own-checks`).

The form is a lane's, not a team's: one team can hold both. In a team with folder zones, a lane cut by folder paths
over a shared path (mortar's `gitio`) is an owns zone. Its checks sit in the top `jin.toml`, and it is named by the
ids its manifest lists, while the team's folder zones are named by the ids of their own checks (above), never by
path. A lane whose manifest entry lists
`jin_checks` is named by those ids, whatever its path, even a folder zone with a `jin.toml` of its own. Such an entry
also has a `name` key, because the reader finds a lane by its `owns`, else by its name.
- **An entry with `jin_checks` and no `name` is refused** (Orc-Codeteam-jj #23279, from Kong #23199 and zonetool
  #23278). A call for its zone, or for the repository's root, exits 2 with one line on stderr naming the entry, and
  makes no ccjin call. A nameless entry is not taken for "no lane": then a bare `ccjin status` would select every
  zone's checks for that session.
- A session whose lane has no manifest entry at all keeps the path for a session with no lane.

Sources: map note P, both forms; Designer-Tensile's `ledger/reports/M3-starter-check-files.md` §2.

**An owns zone's check lists.** A zone and level can hold more than one check: the starter has `typecheck`,
`zonetool-unit`, `land-scripts-unit` and `integration`, and ccjin ids are unique and matched exactly, never by prefix
(Nagatha, spec-tatertot-stage5#6). So each lane declares, in the manifest, its check ids for each level, for example
`jin_checks = { unit = [...], zone = [...], integration = [...] }` (the key's name is the orchestrator's).
- A gate runs the lane's whole list for its level.
- **The orc zone** has no lane entry. Its check lists are the manifest's top-level `orchestrator_jin_checks`, in the
  same shape, and read as a lane's are (ADR 0086). A team whose orc zone holds an integration test file lists `zone` ids
  there, so that its G4 runs a check and does not fail as a zone that holds tests and selects none (section 2, G4).
  - codeteam-jj's orc zone owns the RITs (`tests/integration`, in the manifest's `orchestrator_owns`). So its `zone`
    list names the check that runs them, `tests-integration`, and orc's G4 runs the RITs.
  - A receipt answers that check when the squash changes nothing it covers, as for a docs-only squash.
- A shared `command` check that holds the type check is listed first at `unit`, and runs first at G1 (5.1).
- `--failed` narrows a `pytest` check only. A `command` check has no test entries, so after a failure it runs again
  whole.

A check's `covers` takes folders and files, not globs. So in an owns zone, a lane whose files are a glob list is
covered by the folders those files sit in. Two lanes that share a folder both run again when it changes: safe, at the
cost of runs.

**Cover.** A unit or zone check covers its zone's paths, by `"package"` or by declared paths (Tensile §8). It never
covers the whole repository, because a receipt for the whole repository goes stale on any change anywhere.

**Which integration checks run.** G7 on a ccjin team runs, from the top of the integration folder, every integration
check whose covers take in a file the batch changed, whatever form its lanes take (Orc-Codeteam-jj #23249 and #23250,
for creator #23226). Moot and aimodel declare their cross-zone checks in the top `jin.toml`. G7 named zones by path
and lanes by ids, so it never selected those checks, and batches published with their integration tests unrun.
- **ccjin 0.4.0 or later** selects by cover. G7 passes it the batch's changed files that exist in the tree:
  `ccjin run --level integration <files>`. Exit 2 means no check covers them, and nothing runs.
- **ccjin 0.3.0** cannot select by file. G7 runs `ccjin run --level integration .` on every batch, so every
  integration check the team declares runs. That is slower, and never silent.
- The landing script reads the installed ccjin's version and takes the matching form.

v5.5 §8 step 2's reach still lists the changed functions and the kits that call them, for routing failures (v5.5 §8
step 3). Bob's rule for it (D615, creator #8297), "integration tests only the changed kit and the kits that touch it,
never every kit", holds on 0.4.0 through the checks' covers. On 0.3.0 it gives way until 0.4.0 is installed, because
an unrun integration test is worse than an extra one.

ccjin's first release has no `--reach`, `--reach-ok` or `--only` (map note Q). They wait on Tessera, in Tensile's
milestone 4. `--reach` runs only the tests Tessera (Code Chi Ting, tool `ts`) names, so no gate uses it until
Tessera's answers are proven complete: "Ting guides investigation; it does not decide which tests run until its answers are proven complete" (Bob,
2026-12-02, creator #23385). After that, it may be used only at the integration level. Unit and zone checks are proven
only by whole runs.

## 2. Each gate

**G1** (v5.5 §4 step 3)
- **Folder:** the RWT.
- **What runs:** `ccjin run <the zone's unit checks>`, in the form section 1 gives: the ids of the zone's own unit
  checks for a folder zone, `ccjin run <the lane's unit ids>` for an owns zone. After a failure, `ccjin run <check> --failed`,
  then the whole check, for a `pytest` check; a `command` check runs again whole.
- **Receipts written in:** the RWT's working copy.
- **How they reach the published commit:** they are saved into the request's commits like any edit (jj snapshots the
  working copy; under Wuji, `ccwuji save`). The join carries them to the zone, and the squash carries them on.

**G2** (v5.5 §4 step 4)
- The reviewer reads `ccjin status` and `ccjin show`. A finding follows 5.3 (section 4).
- Nothing runs and no receipt is written.

**G3, the join** (v5.5 §5)
- **Folder:** the RWT.
- **What runs:** after a rebase, `ccjin status <the zone's unit checks>` names what the move left unproven. G1 runs
  again as `ccjin run`, and receipts answer the checks the move left alone.
- **Receipts:** as G1.

**G4** (v5.5 §6)
- **Folder:** the ZWT, at the zone's tip. For a member of a landing set, on the merge of the zone with its partners
  (v5.5 §17 step 4).
- **What runs:** `ccjin run <the zone's zone checks>`: the ids of the zone's own zone checks for a folder zone
  (section 1), the lane's `zone` ids for an owns zone. Never `--level zone <zone path>`.
- **A zone with no zone check:** G4 records `no zone tests` and passes only when the zone has no check id at level
  `zone` and holds no integration test file (below). A zone with no zone check id that holds one fails G4: its
  integration tests would otherwise pass under no check. Bob, 2026-12-07, through creator #25410 (2): a zone test
  that selects no checks for a zone that has tests "must fail. Only a zone with no tests at all may pass with none."
  (On 12-07 moot's AriaMcpKit passed G4 with `no zone tests` while it held Swift and Rust integration tests,
  Orc-Moot's evidence for creator #23707.) Bob narrowed it on 12-08 (creator #26260): only integration-group test
  files count. A zone that holds only unit or validation tests passes, since G4 runs ZITs and its unit tests still
  run at G1. Before that, the rule failed 12 moot lanes that hold only unit tests, ContextDistillLib and
  SubstrateTypes among them. The failure names the zone and its first integration test file in path order, and says
  the zone needs a zone check for its tests. In both cases G4 does not call `ccjin run`.
  - **Holds an integration test file:** in the tree G4 tests (the ZWT at the zone's tip, or a set member's merge),
    one of the zone's own files is a test file by `share/codeteam_test_file.py`'s `is_test_file`, with the team's
    `test_globs`, and its path below the zone holds a folder named `integration`, in any case: the integration group's
    folder of rule 11 (Rust and Python `tests/integration/`, Swift `Tests/Integration/`). A folder zone's own files
    are those under its folder, less the folders of the zones nested in it, as its own checks are read (section 1).
    An owns zone's own files are those its owns entries match. The test is by path only, so a test written inside a
    source file, such as a Rust `#[cfg(test)]` module in place, is not seen, and neither is an integration test kept
    in a folder of another name.
  - For a folder zone, G4 learns that it has no zone check from the zone's own check files (section 1): the zone has
    no zone check when they declare none at level `zone`.
  - A check file with an error does not mean "no zone check", nor does a problem ccjin reports for one. G4 fails.
  - For an owns zone, G4 learns it from the lane's `zone` ids: the zone has no zone check when the lane lists none.
    For the orc zone, those are `orchestrator_jin_checks.zone` (section 1, "An owns zone's check lists").
  - G4 makes no `ccjin status` call to learn either. Only exit 0 passes G4. When `ccjin` cannot start, or
    `ccjin run <ids>` exits other than 0 or 1, G4 fails as well, and never records `no zone tests` from it.
- **Exit 4 is not a pass:** `ccjin` exit 4 means a selected check ran to its end and ran no test (SPEC-tensile :307,
  verdict `no tests` :288). G4 does not pass it, and exit 4 never proves (:245). A `--level` that selects no check is
  exit 2 (:302).
- **Receipts written in:** the ZWT's working copy.
- **How they reach the published commit:** after the pass, and before the hold on G3 is lifted, the coordinator
  commits them on the zone as one receipts-only commit. All of it runs under the lock the run held (the zone's ZIT
  lock; under Wuji, `ccwuji commit-files` also takes the zone's join lock, section 7 item 1), and nothing runs again:
  1. Capture the run's receipts as a file set against the commit the run tested (section 2, "A receipts file set").
  2. Put the ZWT on a new change at the zone's tip: `jj new <zone>` (under Wuji, `ccwuji folder refresh`). For a set
     member this is the return to the zone that v5.5 §17 step 4 makes anyway. The zone never moves onto the partner
     merge, so no partner's code enters the zone or its squash.
  3. Replay the file set there.
  4. Commit `validation/jin/` alone on the zone.
     - Under jj: `jj commit -m "receipts: G4" validation/jin`, then `jj bookmark move <zone> --to @-`.
     - Under Wuji: `ccwuji commit-files validation/jin` (section 7, item 1).

  Any other difference the run left in the folder stays out of the commit. The G4 record lists it by path; it does
  not refuse the zone. The zone's squash then holds the receipts.
- **What `ccjin status` shows after a set member's G4:** at the zone's tip, a check is proven where the partners changed
  nothing in its cover, and unproven where they did, since the receipt was made on the merged tree. G8 counts that
  receipt on the set's merged tree in integration.

**The squash** (v5.5 §7 step 1)
- Nothing runs. A squash leaves the covered code as it was, so it stays proven and carries its receipts. Tensile §8:
  "A new commit, a rebase or a squash that leaves the covered code the same" means no run.
- The receipts are inside the squash.

**G5** (v5.5 §7 step 3)
- Kong reads the squash. `validation/jin/** -diff` keeps receipts out of the diff he reads (Tensile §7, "Out of
  review").
- His code-wrong findings follow 5.3.
- On a team with approval by the landing tool (v5.5 §21), no one reads the squash before it lands. The tool asks
  `ccjin proven` of the squash for its zone's unit and zone checks, and approves it when they pass.

**G6** (v5.5 §8 step 1)
- For each squash, `ccjin proven <squash> --json` for its landing record (5.4).
- No receipt is written.

**G7** (v5.5 §8 step 3)
- **Folder:** integration, after the merges.
- **What runs:** the integration checks that cover the batch's changed files, as section 1 says: `ccjin run --level
  integration <files>` on ccjin 0.4.0 or later, `ccjin run --level integration .` on 0.3.0. The landing script runs it
  itself; every receipt is
  signed by the build that writes it (5.5). It takes the place of zone-tool's test steps only. G7's compile and check
  steps run beside it as before, so no team loses a G7 check while its check files declare none for them.
- **Receipts written in:** the integration folder's working copy.
- **How they reach the published commit:** the landing script commits them as one receipts-only commit on
  integration before G8, with any G9 receipts that are waiting (G9 below), under the land lock.
  - Under jj: capture the run's receipts as a file set, `jj new integration`, replay it with any waiting G9 file set,
    then `jj commit -m "receipts: G7" validation/jin` and `jj bookmark move integration --to @-`.
  - Under Wuji: `ccwuji commit-files validation/jin` (section 7, item 1).

  Any other difference in the folder stays out of the commit. The landing record lists it by path; it does not
  refuse the landing.

**G8** (v5.5 §8 step 4)
- **Folder:** integration.
- **What runs:** `ccjin proven <integration> --json`. There is no trust base: a receipt counts when its signature
  matches the build it names (5.5). The answer goes in the landing record, check by check, and the publish goes ahead
  whatever it says.
- **How the receipts reach the published commit:** the published commit is the receipts commit, so it proves itself
  (Tensile §12, "At landing").

**G9** (v5.5 §10)
- **Folder:** the validation host's clone.
- **What runs:** `ccjin run --level integration` and `ccjin run --level validation`: every check at those two levels,
  the RITs and the drive, as v5.5 §10 step 3 gives them (rule 11: validation runs "all the RITs again as a safety
  net"). A receipt answers each check that is unchanged. The rest run, whether fresh, stale, failed or disputed.
  - **The environment.** Each run carries the team's environment for its own group, the tier's `remote_env` on top, as
    section 1's level table pairs groups with levels. The integration run carries the integration group's
    (`CODETEAM_TEST_GROUP=integration`), and the validation run carries the validation group's
    (`CODETEAM_TEST_GROUP=validation`).
  - **No check at any other level.** Unit and zone checks are G1's and G4's: "A zone's own tests (its ZUTs and ZITs)
    are not run again here" (v5.5 §10 step 3). A unit or zone check that a merge leaves unproven is run by its own
    gate. For a zone check, that is the zone's G4 after its move onto the new origin (v5.5 §6 step 5).
  - **A level no gate here runs**, such as tessera's `harness`, is never run at G9 either. Its own runner runs it,
    with its own environment (creator #23909 (b), from tessera #23901: each validation run started parity's four
    harness checks, which had no receipt yet, without their `PARITY_*` environment, and they failed).
  - **A remote validation tier** (`[land.alphallm]`). G9 reads ccjin's receipts off the clone's disk, so they come
    back only from a validation tier on this machine. Until G9 can bring receipts back from a remote host, a ccjin
    team whose validation tier is remote runs the tier's own suite there at G9, as a team without ccjin does, and
    holds no receipts from it. A publish with no check after it costs more than a check that leaves no receipts
    (creator #24040: from 18:40 on 12-02, moot published with no G9, after its validation runner restarted on code that
    refused a remote tier; until 18:11 the old runner had run the suite on alphaLLM).
- **Receipts written in:** the host's clone.
- **How they reach the published commit:** `codeteam-land` brings back the host's whole change under
  `validation/jin/` against the commit it tested, as a receipts file set (below): new receipts, test-name lists,
  replacements and removals. Not `git diff`: ccjin writes its files untracked, and `git diff`
  misses them (Nagatha, spec-tatertot-stage5#5). New files alone are not enough either: a run replaces its check's
  earlier receipt, and a replaced receipt left beside its replacement can make the check `disputed` (map note R).
- **Where it waits:** outside the integration folder, as a file set the landing script holds (Designer-Mortar, S-230,
  #10330). At the next landing, after the merges (G6; `ccwuji land` under Wuji), the script applies it in the integration
  folder, and the G7 receipts commit takes it with G7's own.
  - Why not wait in the folder: `ccwuji land`, `ccwuji back-out` and `ccwuji publish` refuse while an untracked file is in the way.
    Squashes carry receipts too, and a `tests-<hash>.txt` can recur at the same path, so a waiting file could stall a
    landing.
  - The same holds under jj, where a waiting change would be snapshotted into the folder's working-copy commit and
    moved with it.

  Until a batch lands, nothing needs the change: it answers only a later `ccjin proven`.

**Why a receipts-only commit costs nothing.** Receipts are outside every cover. Tensile §7: "Adding a receipt never
changes what any check covers".
- The commit changes no check's key, so it needs no G1 or G4 run.
- It keeps Kong's approval, because it falls outside the squash. A G4 receipts commit sits on the zone before the
  squash is made; a G7 receipts commit sits on integration after it.
- It holds nothing but `validation/jin/`. A change to a `jin.toml` would change a check's definition, and
  with it the key (map, "Why a receipts-only commit proves its parent's tree").

**A receipts file set.** How receipts are carried from the folder a run made them in to the commit that holds them.
G4, G7 and G9 use it.
- **Capture** compares the folder's `validation/jin/` with the tested commit's tree, untracked files included:
  each file that is new, changed or removed. It is never `git diff`, which misses untracked files, and ccjin writes its
  files untracked (map, Store at 46bb0026).
- **Replay** writes each new or changed file, and deletes each removed file only if it is still there. A same-named
  file is the same file, because a receipt's name is its content's hash, so a file already in place is left as it is.
  Replaying a set twice, or onto a folder that already holds part of it, changes nothing more.

## 3. A batch made smaller at G7

v5.5 §8 step 3 stands as that spec now gives it:
- each squash the step traces the failure to goes back. A failure that names a missing item goes first to each
  squash whose diff removed that name, whichever zone owns the file that failed;
- integration returns to origin;
- the rest of the batch is merged again;
- "the rest lands through G8".

There is no second G7.

**Until Tensile's write-back is built, nothing is carried from the first G7.**
- Tensile §7 says `ccjin run` writes a store-held receipt for this code into `validation/jin/` and answers from it.
  ccjin's first release does not: a receipt held only in the store falls through, and the check runs (map note S).
- So the receipts commit from the first G7 goes with integration's return to origin.
- G8 names in the landing record every integration check the smaller tree leaves unproven, and G9 runs it.
- This costs G9 runs and is never wrong.

**Once the write-back is built** (section 7, item 2), the receipts the smaller tree can still use are carried:
1. After the merge again, the script asks `ccjin status --level integration <the smaller batch's changed files>
   --json` in the integration folder, or `.` in place of the files on ccjin 0.3.0, as section 1 says.
2. For each check that a stored whole-run receipt answers for the new tree, marked by its own `--json` member, the
   script runs `ccjin run <check>`. That writes the receipt in and runs nothing.
3. The script never calls `ccjin run` on a check that no stored whole-run receipt answers. That would be a second G7.
4. Every check left unproven is named at G8, and G9 runs it.

**Once a gate uses `--reach`** (section 1), a reach receipt still never answers a `ccjin run` (Tensile §13). It reaches the smaller tree
only through a Tensile operation that writes it without running anything. Until there is one, its check is unproven
at G8 and runs at G9.

## 4. The items

### 5.1 The record moves to `ccjin`

`zone-tool test`, `test-status`, `covered` and `commit-record` give way to `ccjin run`, `ccjin status` and `ccjin proven`. The
gates call `ccjin` as section 2 says. The map's rows 1-24 say what each call becomes.

zone-tool's own rules stay, and read ccjin's answers. Objective 5.1, and Tensile §17: "They read receipts; they are not
in the tool".

| Rule | How it reads ccjin's answers |
|---|---|
| Type-check first | The lead runs the `command` check at level `unit` before the others |
| The budget of whole runs, and the coordinator's grant | None on a team that tests through ccjin: ccjin decides which runs are needed, and an answer from a receipt is free (SPEC v5.5 §1 principle 8; ADR 0141). zone-tool's `job submit` and `test` neither count those runs against `ZONE_WHOLE_BUDGET` nor refuse them. A team without ccjin keeps the budget as zone-tool counts it |
| The failing tests alone before the whole zone | `ccjin run <check> --failed`, then the whole check, for a `pytest` check. A `command` check runs again whole |
| An answer from a receipt before a job is queued (`job submit --cached`) | `job submit` asks `ccjin status` whether the run's checks are proven, and when they are, prints the answer and writes no job. The lookup never keeps a job off the queue: when `ccjin status` has not answered within `CODETEAM_CCJIN_STATUS_WAIT` seconds (default 10), submit reads the checks as not proven and queues the job, which answers for itself. Only this lookup is bounded, and the bound ends only the waiting (SPEC-time-limits §3 item 2): the lookup is not stopped, and runs to its end. On moot, the lookup took 45 and then 20 minutes in CorpusKit's folder, with the job off the queue meanwhile (creator #24439 (2), zonetool #24521) |

`.test-record*` and `zone-test-commits.jsonl` stop being written for a team on Tensile. The join's exceptions for
records (`untrack_test_records`, and `uncommitted(except_records=True)`) go for that team, because receipts are work
and ride the commits (map row 12). The landing reads `ccjin proven` in their place.

**Done when** (objective): landing asks `ccjin proven` of the tree it is about to publish; a run made in a request folder
is not made again in the zone folder for the same code; and runs repeated on unchanged code are counted before and
after the switch (`saved.runs_made` and `saved.runs_answered`, nested under `saved` in each `ccjin run --json`
answer; map row 22; zone/docs/INTERFACE.md "Counting runs").

### 5.2 The test-runner seat goes

The lead runs `ccjin run` itself and reads its short report. The catalog's role files, installed by `creator`, start the
test runner; for a team on Tensile they drop that seat.

Designer-CodeteamJJ tells `creator` when a team is ready (plan section 6, item 2). v5.5 keeps its test writer
(objective 5.2).

**Done when:** the seat is gone from that team's role files, and the tokens a request spends on test runs are counted
before and after.

### 5.3 A code-wrong finding names its receipt

A finding that says the code does the wrong thing carries one field, `receipt`. Its value is one of:
- the id of the receipt that shows the fault;
- `none`, meaning no run shows it. Such a finding is still a finding (objective 5.3).

The field is recorded with the finding (`codeteam-land finding`, and Kong's and Nagatha's records). The findings
count (tatertot 1.2) counts each kind. On a ccjin team it gives three counts:
- the findings that name a receipt;
- those that say `none`;
- those recorded without the field.

The findings inside a sent-back round carry no receipt field and are not in it.

**Done when:** the landing records carry the field, and the count of each kind is known.

### 5.4 A squash's landing record names its receipts

At G6, before its merge, the landing records for each squash the result of `ccjin proven <squash> --json`. For each
check, the record holds:
- its kind, which is the grade of the evidence (Tensile §9); no separate grade is kept;
- its level;
- its verdict;
- its receipt id.

The batch's G8 answer (section 2) is recorded beside it.

**Done when:** a landed squash's record lists them.

### 5.5 Every receipt is signed by the build that wrote it

Jin's charter, "always true" 8 (Bob, 2026-11-24): every receipt is signed with a key built into `ccjin` from the source
commit it was built from. Every copy of one build signs alike, on every machine, and a new build signs differently.

- **Nothing is set up.** There is no key file, no password, no signer job, no `signed` marking on a check, no public
  key file in the repository and no `--trust`. Every check at every level is signed, by whoever runs it: the lead at
  G1, the coordinator at G4, the landing script at G7, the validation host at G9.
- **What counts:** `ccjin proven` accepts a receipt from any build whose signature matches the build the receipt names.
  A receipt with no valid signature proves nothing.
- **What reruns:** `ccjin run` skips a check only on a receipt written by this same build (Jin's charter, "what it does"
  4). So each time a new `ccjin` build is installed, every check runs once again; after that, receipts answer as before.
- **What it does not stop:** an agent working as the same macOS user can edit the integration folder while G7 runs.
  An edit left in place changes the tree ccjin hashes, so the receipt does not answer the published commit, and G7's
  commit lists the edit by path. An edit made and undone during the run is not seen by ccjin's before and after hashes
  (Tensile §8), and is in no squash Kong read. Decision 7 says why the run is not sealed. The signature stops a
  receipt made up after the fact, which is this item's case.

**Done when** (objective): `ccjin proven` passes at landing on a receipt the build signed, and a receipt an agent made up
does not.

## 5. A team that takes Tensile

- **`root_files`:** the top `jin.toml`, `validation` and `.gitattributes`, so every folder holds them. For folder
  zones, each zone's own `jin.toml` lies inside its zone path (map note T); owns zones have only the top one
  (section 1). The `.gitattributes` line is `validation/jin/**
  -diff`.
- **Walls:** `validation/jin/` is writable inside every zone's walls.
- **Guard:** only `ccjin` writes under `validation/jin/`. Tensile leaves that rule to the harness (Tensile §7,
  guard 3; map row 24). For a team on Tensile, the zone guard refuses an agent's Edit or Write there. A hand-made
  receipt carries no valid signature, so it proves nothing even before the guard is in place (5.5).
- **A sparse folder without a covered path:** ccjin refuses with the fix and never runs wrong (Tensile §8). codeteam-jj
  widens the folder first, as `folder-widen` does for generated inputs (map note P).
- **codeteam-jj's own checks:** they start from Designer-Tensile's Python starter (`M3-starter-check-files.md` §2).
  - Every check sets `CODETEAM_TEST_GROUP` in its `env`, because v2's `conftest.py` reads it.
  - Every check sets `PYTHONDONTWRITEBYTECODE=1`, so that no check writes into its own covered paths and ends
    `broken`.
  - The hyphenated test scripts run as `command` checks, with an exit code and no test entries, until Stage 6.4
    folds them into pytest.
  - Each lane's file lists and `covers` folders come from that lane's `owns`.
- **Proof:** each wiring is proven by a push-up on a throwaway team, then on one real team.

## 6. What `ccjin status` shows after each move

A proof stands only while the covered code and the check's definition are unchanged (Tensile §8). Nobody assumes a
receipt survived a move; `ccjin status` says. Receipts never conflict: each file is named by its content's hash and is
never edited (map, "What each move does to a receipt").

| Move | What `ccjin status` then shows |
|---|---|
| A join onto a zone that has not moved (v5.5 §5 step 3) | The same tree: everything the request proved stays proven |
| A join after a rebase (v5.5 §5 step 2) | Unproven: the checks whose covered code the zone's newer commits changed. Proven: the rest. G1 again runs only the unproven ones |
| The zone's squash (v5.5 §7 step 1) | The same tree as the zone's last commit: proven as the zone was |
| A squash that holds a change back (v5.5 §19) | Unproven: the checks covering the held-back paths. G4 runs the zone's checks again on the squash alone (v5.5 §19 step 4). G8 names any integration or validation check still unproven, and G9 runs it. The hold-back is not held for them |
| A zone moved onto a new origin (v5.5 §9 step 3) | Unproven: the zone checks whose cover the new origin changed. G4 runs again (v5.5 §6 step 5), and receipts answer the rest |
| A merge that leaves two receipts on one check and platform, one `proven` and one `failed` | `disputed` (Tensile §9), counted as not proven at G8. The gate of its level settles it with a whole run: G9 for an integration or validation check, the zone's next G4 for a zone check, and G1 for a unit check once a request changes what it covers |
| A batch made smaller after a G7 failure | Section 3 |

## 7. What the maps answered, and what is still to be built

1. **A receipts-only commit under Wuji.** Designer-Mortar answered on 2026-11-22 (#10317; Mortar's gap G8, S-227;
   `team-mortar/design/Designer-Mortar/ledger/reports/M9-jj-to-mr-map.md`, "Receipts written in a zone folder or the
   integration folder").
   - **The verb:** one harness verb does both commits. Its name is `ccwuji commit-files <path>... [--message
     <text>]` (Wuji SPEC-cli 06).
   - **G4:** in the zone folder, it commits the named paths onto `zone/<z>` under the zone's join lock. Off the zone's
     tip it refuses, so `ccwuji folder refresh` comes first.
   - **G7:** in the integration folder, it commits onto integration under the land lock. It works only in the landing
     state, through the op's own intent, so the guard allows it. `ccwuji back-out` drops it with the rest of the landing.
   - **When:** it is built after Mortar 0.3.0. Until then a team on Wuji cannot take Tensile's records, and no team
     can be on Wuji before milestone 7 in any case.
   - **G9's receipts** (the map's gaps table; Designer-Mortar, S-230, #10330): they wait outside the integration
     folder, as a file set the landing script holds. They are applied after `ccwuji land` and taken by `ccwuji commit-files`
     with G7's (section 2, G9).
2. **Tensile's write-back** (map note S). Its gap is owned by tensile's receipts and cli lanes, inside Tensile's
   milestone 3. It has two parts:
   - `ccjin run` writes a store receipt that answers this code into `validation/jin/`, answers from it, and runs
     nothing, as Tensile §7 says;
   - a `--json` member marking such a check (for example `"in_store_only": true`). Today the mark is only in the
     reason's text.

   Until both land, section 3 carries nothing. This does not block the first team.
3. **Signing:** settled with Bob on 2026-11-24 (Jin's charter, "always true" 8): the key is built into each `ccjin`
   build from its source commit. It is written into 5.5. Nothing is left for codeteam-jj to build or for Bob to make.
4. **The starter check file for Python with pytest:** answered (Designer-Tensile's `M3-starter-check-files.md` §2,
   #10336). Section 1 has its naming rule and section 5 its settings.
5. **`--reach`** (map note Q). Tensile builds it with Tessera, in its milestone 4. This does not block the first team.

Each answer lands as a change to this file.

## 8. Decided here

Designer-CodeteamJJ, 2026-11-22. Each decision fills a gap the objective and Tensile's spec leave to the harness.

1. **G4's receipts are a receipts-only commit on the zone, made before G3's hold is lifted.**
   - Why: the squash then carries the zone's proof, and no join can slip between the run and the commit.
   - Not chosen: running the zone checks again on the squash. That is a run on code already proven (Tensile §8).
   - Not chosen: leaving G4's receipts out of history. `ccjin proven` of the published commit could not see them.
2. **G7's receipts are one receipts-only commit on integration before G8.**
   - Why: the published commit proves itself (Tensile §12).
   - Not chosen: a landing-tool cut after the publish. It publishes a commit without its proof, and adds a second
     publish.
3. **G9's receipts, removals included, ride the next batch's receipts commit.** Until then they wait as a file set
   outside the integration folder (S-230).
   - Not chosen: waiting in the integration folder. An untracked file there can stall `ccwuji land`, `back-out` and
     `publish`.
   - Not chosen: a publish of their own. It adds a publish with no code in it.
   - Not chosen: keeping them on the host. They would be lost to every other clone.
4. **Integration checks are picked by cover of the batch's changed files** (2026-12-01, Orc-Codeteam-jj #23250). On
   ccjin 0.3.0, which cannot select by file, every integration check runs. `--reach` is used only as section 1 says:
   not until Tessera's answers are proven complete, and then only at the integration level. Unit and zone checks are
   proven by whole runs.
   - Not chosen: picking them zone by zone from v5.5's reach, as first written. A check declared in the top
     `jin.toml` belongs to no zone's path, so it was never picked.
5. **A smaller batch carries nothing until Tensile's write-back is built.** After that, it carries the whole-run
   receipts that still answer (section 3).
   - Not chosen: carrying through today's `ccjin run`. It would run the checks, and that is a second G7.
   - Not chosen: a second G7. Bob's words rule it out.
6. **No whole-run budget on a team that tests through ccjin** (2026-12-11, ADR 0141; zonetool #31659).
   - Why: ccjin decides which runs are needed, and an answer from a receipt is free, so a count adds nothing (SPEC
     v5.5 §1 principle 8). A team without ccjin keeps zone-tool's budget.
   - Not chosen: counting ccjin's `"answered": false`, as first written (map row 19). Principle 8 replaced it.
7. **G7's run is not sealed, for now.**
   - Why: `--sealed` costs a copy and a cold build at every landing, which is heavy for the compiled teams.
   - The limit this leaves: an edit made in the integration folder and undone during the run is not seen by ccjin's
     before and after hashes (Tensile §8), and is in no squash, so Kong's review does not see it either (Nagatha,
     spec-tatertot-stage5#9). An edit left in place is seen (5.5, "What it does not stop").
   - Sealed can be turned on for one team, and G7 then adds `--sealed`.
   - Not chosen: claiming that Kong's review of the squash guards this case. G7 runs after that review.
