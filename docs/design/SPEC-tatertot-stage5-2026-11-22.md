# Tatertot Stage 5: Tensile takes the test record (the mechanics)

Designer-CodeteamJJ, 2026-11-22, for Bob's #10293 (plan `~/dev_docs/forge-design/27-PLAN-tools-in-use-2026-11-22.md`,
section 4.3).

Sources:
- **The items, and what each is done by:** objective tatertot's Stage 5
  (`~/dev_docs/forge-design/12-OBJECTIVE-tatertot.md`, "Stage 5").
- **What Tensile does:** its own spec (`~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md`, cited as "Tensile §n").
- **What tn's first release does,** where it differs from that spec: Designer-Tensile's map
  (`team-tensile/design/Designer-Tensile/ledger/reports/M3-test-record-to-tn-map.md`, cited as "map row n" or
  "map note X"; read against tensile `develop` 46bb0026).
- **The gates:** branch flow v5.5 (`SPEC-branch-flow-v5.5.md`, cited as "v5.5 §n").

This file rules only what those leave open:
- which check runs at each gate;
- where each gate's receipts are written;
- how they reach the published commit;
- what each record carries.

**When.** The preparation is now. The switch of the records waits until milestone 15 and the rest of Stage 6 are done
(6.2, 6.1 and 6.6; of 6.1, what remains is the step that cuts a work order printing its count of done items and
marking an order that has none). Bob, 2026-11-21, #8265,
Q-stage5-after-tessera (a). The switch also needs `tn` released and
installed here.

**Order of teams.**
1. A throwaway team, by push-up.
2. tensile, once its `tensile.toml` files declare its unit, zone and integration checks.
3. mortar.
4. temperare.

Each change to a gate is proven the way the objective says.

**Nothing here holds a publish.** At G8 the landing asks `tn proven`, records the answer and publishes. A check left
unproven runs at G9 (section 3). Bob, 2026-11-19: "Never hold, refuse or send back work on a rule alone".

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

**How a gate selects a zone's checks.** `tn run <path>` selects the checks whose check file sits at or under that path,
not by what a check covers (map note P). So a gate never names a changed file: a changed file's path selects nothing
and exits 2. What a gate names depends on the team's zones, in one of two forms.

| Zones | Check files | Checks named | "The zone's `<level>` checks" in section 2 means |
|---|---|---|---|
| **Folder zones:** each zone has a folder of its own (tensile) | One `tensile.toml` per zone, in the zone's folder, with that zone's unit, zone and integration checks. The top one holds only the root's (the orc zone's) | as the team likes | `--level <level> <zone path>`. A sparse zone folder sees only its own zone's check file and the root's |
| **Owns zones:** zones are `owns` lists over one folder (codeteam-jj: every lane at `path = "."`) | One `tensile.toml` at the top, with every zone's checks | as the team likes; each id is unique | the ids the lane lists for that level in the manifest (below), named in full: `tn run <id> <id> …`. Never a path: with every zone at `.`, any path selects every zone's checks |

Sources: map note P, both forms; Designer-Tensile's `ledger/reports/M3-starter-check-files.md` §2.

**An owns zone's check lists.** A zone and level can hold more than one check: the starter has `typecheck`,
`zonetool-unit`, `land-scripts-unit` and `integration`, and tn ids are unique and matched exactly, never by prefix
(Nagatha, spec-tatertot-stage5#6). So each lane declares, in the manifest, its check ids for each level, for example
`tn_checks = { unit = [...], zone = [...], integration = [...] }` (the key's name is the orchestrator's, Orc #10439).
- A gate runs the lane's whole list for its level.
- A shared `command` check that holds the type check is listed first at `unit`, and runs first at G1 (5.1).
- `--failed` narrows a `pytest` check only. A `command` check has no test entries, so after a failure it runs again
  whole.

A check's `covers` takes folders and files, not globs. So in an owns zone, a lane whose files are a glob list is
covered by the folders those files sit in. Two lanes that share a folder both run again when it changes: safe, at the
cost of runs.

**Cover.** A unit or zone check covers its zone's paths, by `"package"` or by declared paths (Tensile §8). It never
covers the whole repository, because a receipt for the whole repository goes stale on any change anywhere.

**Which integration checks run.** v5.5 §8 step 2 picks them, as Bob ruled (D615, creator #8297): "integration tests
only the changed kit and the kits that touch it, never every kit". Its reach names the zones, and G7 runs each reached
zone's integration checks, in the form of the table above (map row 15).

tn's first release has no `--reach`, `--reach-ok` or `--only` (map note Q). They wait on Tessera, in Tensile's
milestone 4. When `--reach` comes, it may be used only at the integration level. Unit and zone checks are proven only
by whole runs.

## 2. Each gate

**G1** (v5.5 §4 step 3)
- **Folder:** the RWT.
- **What runs:** `tn run <the zone's unit checks>`, in the form section 1 gives: `tn run --level unit <zone path>`
  for a folder zone, `tn run <the lane's unit ids>` for an owns zone. After a failure, `tn run <check> --failed`,
  then the whole check, for a `pytest` check; a `command` check runs again whole.
- **Receipts written in:** the RWT's working copy.
- **How they reach the published commit:** they are saved into the request's commits like any edit (jj snapshots the
  working copy; under Mortar, `mr save`). The join carries them to the zone, and the squash carries them on.

**G2** (v5.5 §4 step 4)
- The reviewer reads `tn status` and `tn show`. A finding follows 5.3 (section 4).
- Nothing runs and no receipt is written.

**G3, the join** (v5.5 §5)
- **Folder:** the RWT.
- **What runs:** after a rebase, `tn status <the zone's unit checks>` names what the move left unproven. G1 runs
  again as `tn run`, and receipts answer the checks the move left alone.
- **Receipts:** as G1.

**G4** (v5.5 §6)
- **Folder:** the ZWT, at the zone's tip. For a member of a landing set, on the merge of the zone with its partners
  (v5.5 §17 step 4).
- **What runs:** `tn run <the zone's zone checks>`: `--level zone <zone path>` for a folder zone, the lane's `zone`
  ids for an owns zone.
- **Receipts written in:** the ZWT's working copy.
- **How they reach the published commit:** after the pass, and before the hold on G3 is lifted, the coordinator
  commits them on the zone as one receipts-only commit. All of it runs under the lock the run held (the zone's ZIT
  lock; under Mortar, `mr commit-files` also takes the zone's join lock, section 7 item 1), and nothing runs again:
  1. Capture the run's receipts as a file set against the commit the run tested (section 2, "A receipts file set").
  2. Put the ZWT on a new change at the zone's tip: `jj new <zone>` (under Mortar, `mr folder refresh`). For a set
     member this is the return to the zone that v5.5 §17 step 4 makes anyway. The zone never moves onto the partner
     merge, so no partner's code enters the zone or its squash.
  3. Replay the file set there.
  4. Commit `validation/tensile/` alone on the zone.
     - Under jj: `jj commit -m "receipts: G4" validation/tensile`, then `jj bookmark move <zone> --to @-`.
     - Under Mortar: `mr commit-files validation/tensile` (section 7, item 1).

  Any other difference the run left in the folder stays out of the commit. The G4 record lists it by path; it does
  not refuse the zone. The zone's squash then holds the receipts.
- **What `tn status` shows after a set member's G4:** at the zone's tip, a check is proven where the partners changed
  nothing in its cover, and unproven where they did, since the receipt was made on the merged tree. G8 counts that
  receipt on the set's merged tree in integration.

**The squash** (v5.5 §7 step 1)
- Nothing runs. A squash leaves the covered code as it was, so it stays proven and carries its receipts. Tensile §8:
  "A new commit, a rebase or a squash that leaves the covered code the same" means no run.
- The receipts are inside the squash.

**G5** (v5.5 §7 step 3)
- Kong reads the squash. `validation/tensile/** -diff` keeps receipts out of the diff he reads (Tensile §7, "Out of
  review").
- His code-wrong findings follow 5.3.

**G6** (v5.5 §8 step 1)
- For each squash, `tn proven <squash> --json` for its landing record (5.4).
- No receipt is written.

**G7** (v5.5 §8 step 3)
- **Folder:** integration, after the merges.
- **What runs:** `tn run <each reached zone's integration checks>`: `--level integration <zone path>` for folder
  zones, each reached lane's `integration` ids for owns zones. The reached zones' checks marked `signed` are run
  by the signer instead (5.5).
- **Receipts written in:** the integration folder's working copy, with the signer's `.minisig` files beside its
  receipts.
- **How they reach the published commit:** the landing script commits them as one receipts-only commit on
  integration before G8, with any G9 receipts that are waiting (G9 below), under the land lock.
  - Under jj: capture the run's receipts as a file set, `jj new integration`, replay it with any waiting G9 file set,
    then `jj commit -m "receipts: G7" validation/tensile` and `jj bookmark move integration --to @-`.
  - Under Mortar: `mr commit-files validation/tensile` (section 7, item 1).

  Any other difference in the folder stays out of the commit. The landing record lists it by path; it does not
  refuse the landing.

**G8** (v5.5 §8 step 4)
- **Folder:** integration.
- **What runs:** `tn proven <integration> --trust <base> --json`. `<base>` is the published branch as it stood before
  this publish, the batch's origin: `develop` for tensile, mortar and temperare, and `main` for codeteam-jj
  (`teams/codeteam-jj.toml`, `base = "main"`; Kong #10389, Orc's answer). So a key added inside the batch is not
  trusted for the batch (Tensile §7, guard 4). Where `main` is the Backporter's line and lags the origin, as in the
  three tool repos, tn's default trust ref is not used. `--trust` is always given. The answer goes in the landing
  record, check by check, and the publish goes ahead whatever it says.
- **How the receipts reach the published commit:** the published commit is the receipts commit, so it proves itself
  (Tensile §12, "At landing").

**G9** (v5.5 §10)
- **Folder:** the validation host's clone.
- **What runs:** `tn run --level validation`, plus every check that `tn proven <origin>` calls unproven or disputed.
  This is the rule v5.5 §10 step 3 already gives.
- **Receipts written in:** the host's clone.
- **How they reach the published commit:** `codeteam-land` brings back the host's whole change under
  `validation/tensile/` against the commit it tested, as a receipts file set (below): new receipts, test-name lists
  and `.minisig` files, replacements and removals. Not `git diff`: tn writes its files untracked, and `git diff`
  misses them (Nagatha, spec-tatertot-stage5#5). New files alone are not enough either: a run replaces its check's
  earlier receipt, and a replaced receipt left beside its replacement can make the check `disputed` (map note R).
- **Where it waits:** outside the integration folder, as a file set the landing script holds (Designer-Mortar, S-230,
  #10330). At the next landing, after the merges (G6; `mr land` under Mortar), the script applies it in the integration
  folder, and the G7 receipts commit takes it with G7's own.
  - Why not wait in the folder: `mr land`, `mr back-out` and `mr publish` refuse while an untracked file is in the way.
    Squashes carry receipts too, and a `tests-<hash>.txt` can recur at the same path, so a waiting file could stall a
    landing.
  - The same holds under jj, where a waiting change would be snapshotted into the folder's working-copy commit and
    moved with it.

  Until a batch lands, nothing needs the change: it answers only a later `tn proven`.

**Why a receipts-only commit costs nothing.** Receipts are outside every cover. Tensile §7: "Adding a receipt never
changes what any check covers".
- The commit changes no check's key, so it needs no G1 or G4 run.
- It keeps Kong's approval, because it falls outside the squash. A G4 receipts commit sits on the zone before the
  squash is made; a G7 receipts commit sits on integration after it.
- It holds nothing but `validation/tensile/`. A change to a `tensile.toml` would change a check's definition, and
  with it the key (map, "Why a receipts-only commit proves its parent's tree").

**A receipts file set.** How receipts are carried from the folder a run made them in to the commit that holds them.
G4, G7 and G9 use it.
- **Capture** compares the folder's `validation/tensile/` with the tested commit's tree, untracked files included:
  each file that is new, changed or removed. It is never `git diff`, which misses untracked files, and tn writes its
  files untracked (map, Store at 46bb0026).
- **Replay** writes each new or changed file, and deletes each removed file only if it is still there. A same-named
  file is the same file, because a receipt's name is its content's hash, so a file already in place is left as it is.
  Replaying a set twice, or onto a folder that already holds part of it, changes nothing more.

## 3. A batch made smaller at G7

v5.5 §8 step 3 stands as Bob wrote it:
- the failing squash goes back;
- integration returns to origin;
- the rest of the batch is merged again;
- "the rest lands through G8".

There is no second G7.

**Until Tensile's write-back is built, nothing is carried from the first G7.**
- Tensile §7 says `tn run` writes a store-held receipt for this code into `validation/tensile/` and answers from it.
  tn's first release does not: a receipt held only in the store falls through, and the check runs (map note S).
- So the receipts commit from the first G7 goes with integration's return to origin.
- G8 names in the landing record every integration check the smaller tree leaves unproven, and G9 runs it.
- This costs G9 runs and is never wrong.

**Once the write-back is built** (section 7, item 2), the receipts the smaller tree can still use are carried:
1. After the merge again, the script asks `tn status <each reached zone's integration checks> --json` in the
   integration folder, in section 1's form.
2. For each check that a stored whole-run receipt answers for the new tree, marked by its own `--json` member, the
   script runs `tn run <check>`. That writes the receipt in and runs nothing.
3. The script never calls `tn run` on a check that no stored whole-run receipt answers. That would be a second G7.
4. Every check left unproven is named at G8, and G9 runs it.

**When `--reach` comes,** a reach receipt still never answers a `tn run` (Tensile §13). It reaches the smaller tree
only through a Tensile operation that writes it without running anything. Until there is one, its check is unproven
at G8 and runs at G9.

## 4. The items

### 5.1 The record moves to `tn`

`zone-tool test`, `test-status`, `covered` and `commit-record` give way to `tn run`, `tn status` and `tn proven`. The
gates call `tn` as section 2 says. The map's rows 1-24 say what each call becomes.

zone-tool's own rules stay, and read tn's answers. Objective 5.1, and Tensile §17: "They read receipts; they are not
in the tool".

| Rule | How it reads tn's answers |
|---|---|
| Type-check first | The lead runs the `command` check at level `unit` before the others |
| The budget of whole runs, and the coordinator's grant | Counted from each `tn run` whose `--json` says `"answered": false` for a whole run (map row 19). An answer from a receipt is free, as now. Receipts in commits under-count, because a replaced receipt leaves the working copy before any commit |
| The failing tests alone before the whole zone | `tn run <check> --failed`, then the whole check, for a `pytest` check. A `command` check runs again whole |

`.test-record*` and `zone-test-commits.jsonl` stop being written for a team on Tensile. The join's exceptions for
records (`untrack_test_records`, and `uncommitted(except_records=True)`) go for that team, because receipts are work
and ride the commits (map row 12). The landing reads `tn proven` in their place.

**Done when** (objective): landing asks `tn proven` of the tree it is about to publish; a run made in a request folder
is not made again in the zone folder for the same code; and runs repeated on unchanged code are counted before and
after the switch (`runs_made`, `runs_answered` in `--json`; map row 22).

### 5.2 The test-runner seat goes

The lead runs `tn run` itself and reads its short report. The catalog's role files, installed by `creator`, start the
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
count (tatertot 1.2) counts each kind.

**Done when:** the landing records carry the field, and the count of each kind is known.

### 5.4 A squash's landing record names its receipts

At G6, before its merge, the landing records for each squash the result of `tn proven <squash> --json`. For each
check, the record holds:
- its kind, which is the grade of the evidence (Tensile §9); no separate grade is kept;
- its level;
- its verdict;
- its receipt id.

The batch's G8 answer (section 2) is recorded beside it.

**Done when:** a landed squash's record lists them.

### 5.5 Receipts for the record are signed

From Designer-Tensile's `ledger/reports/M3-signing-at-landing.md` (S-104), with signing and the key as Bob ruled on
2026-11-23 (tensile #1620: minisign, with the key stored the same way on Mac, Linux and Windows) and Designer-Tensile
designed (`ledger/reports/D-signing-tn.md`, tensile #1643; creator #14206): tn signs, and no OS key store is used.
Tensile §7, guard 4.

- **Which checks:** the checks run for the record, at levels `integration` and `validation`, each marked
  `signed = true`. Unit and zone checks stay unsigned. Agents make their receipts at G1 and G4, and signing them
  would mean a second run of every one.
- **Who signs:** the signer, a launchd-owned job outside every agent's process tree, as the build queue's runner is
  (`bin/codeteam-slot`). The landing script does not sign. It hands the signer a job file and gets back the receipts
  written and signed. The signer runs no minisign of its own: tn signs. The signer is codeteam-jj's to build (launchd
  on this Mac; systemd or a scheduled task on another platform), and `creator` installs its program outside every
  agent's walls.
- **What it runs:** at G7, in the integration folder after the merges, `tn run --fresh --sign --json <the reached
  zones' signed checks>`, with `TENSILE_SIGNING_PASSWORD` (or `TENSILE_SIGNING_PASSWORD_FILE`) set in the signer's
  own environment and in no agent's. `--fresh` is needed because `tn run` answers a signed check from an agent's
  unsigned receipt, and tn refuses `--sign` without it (exit 2). Designer-Tensile's design adds `--sealed`; whether
  the signer seals is still Bob's call (decision 7).
- **What it signs:** tn signs exactly the receipts that run wrote, each as `<file>.minisig` with the trusted comment
  `tensile <check> <receipt id>`, never a file it is handed. tn loads and decrypts the key before it runs anything: a
  missing key or a wrong password exits 3 and runs nothing.
- **At G9:** the same, on the validation host, for the signed `validation` checks and any signed check left unproven.
  The `.minisig` files travel with the host's receipts (section 2, G9).
- **The key:** a minisign key that Bob makes once, with a password, with `tn key new`. Only Bob makes it; no agent may
  hold it.
  - The key file is `signing.key` in tn's key folder, `<config>/tensile/` (`<config>` is the platform's config
    folder: `~/Library/Application Support` on this Mac), mode 600, or the path `TENSILE_SIGNING_KEY` names. It stays
    in minisign's password-encrypted format, outside every repository and every agent's folder; tn refuses a key path
    inside a git or jj working copy.
  - The password reaches tn only through the signer's environment (above). No Keychain item or other OS key store is
    used.
  - `tn key new` prints the public line. It is pasted whole into `validation/tensile.pub`, and lands through review in
    the orc zone, on the trusted ref, before any check is marked `signed`.
  - Rotation: make the new key at a new `TENSILE_SIGNING_KEY` path (`tn key new` refuses an existing key), land its
    line, sign with it from then on, and remove the old line once nothing that matters is signed by it.
- **Order:**
  1. Tensile releases a tn with `tn key new` and `tn run --sign` (Tensile's milestone 4; tn 0.2.0 has neither).
  2. Bob makes the key.
  3. The orc zone lands `validation/tensile.pub`.
  4. codeteam-jj builds the signer and the G7 and G9 steps.
  5. Each team marks its integration and validation checks `signed`, once the zone guard refuses agent writes under
     `validation/tensile/` (section 5, Guard).
  6. The proof, below.
- **What it does not stop:** an agent working as the same macOS user can edit the integration folder while the
  signer's run is under way. An edit left in place changes the tree tn hashes, so the receipt does not answer the
  published commit, and G7's commit lists the edit by path. An edit made and undone during the run is not seen by
  tn's before and after hashes (Tensile §8), and is in no squash Kong read: the signature then vouches for a run of
  code nobody reviewed. `--sealed` closes that case; decision 7 states why it is off. The signature stops a receipt
  made up after the fact, which is this item's case.

**Done when** (objective): `tn proven` passes at landing on a check marked `signed`, and a receipt an agent made up
does not.

## 5. A team that takes Tensile

- **`root_files`:** the top `tensile.toml`, `validation` and `.gitattributes`, so every folder holds them. For folder
  zones, each zone's own `tensile.toml` lies inside its zone path (map note T); owns zones have only the top one
  (section 1). The `.gitattributes` line is `validation/tensile/**
  -diff`.
- **Walls:** `validation/tensile/` is writable inside every zone's walls.
- **Guard:** only `tn` writes under `validation/tensile/`. Tensile leaves that rule to the harness (Tensile §7,
  guard 3; map row 24). For a team on Tensile, the zone guard refuses an agent's Edit or Write there.
  - Until it does, `tn checks` at a gate catches a hand-made file, but only while none of the team's checks is marked
    `signed`. tn's first release reads `tn checks`' trusted keys from `main` (only `status` and `proven` take
    `--trust`), and reports every unsigned receipt of a signed check, the agents' own included, as a problem (Nagatha,
    spec-tatertot-stage5#7).
  - So the guard's refusal is in place before a team marks any check `signed` (5.5, order step 5).
  - Not chosen: asking Tensile for `tn checks --trust`. The guard is needed in any case.
- **A sparse folder without a covered path:** tn refuses with the fix and never runs wrong (Tensile §8). codeteam-jj
  widens the folder first, as `folder-widen` does for generated inputs (map note P).
- **codeteam-jj's own checks:** they start from Designer-Tensile's Python starter (`M3-starter-check-files.md` §2).
  - Every check sets `CODETEAM_TEST_GROUP` in its `env`, because v2's `conftest.py` reads it.
  - Every check sets `PYTHONDONTWRITEBYTECODE=1`, so that no check writes into its own covered paths and ends
    `broken`.
  - The hyphenated test scripts run as `command` checks, with an exit code and no test entries, until Stage 6.4
    folds them into pytest.
  - Each lane's file lists and `covers` folders come from that lane's `owns`.
- **Proof:** each wiring is proven by a push-up on a throwaway team, then on one real team.

## 6. What `tn status` shows after each move

A proof stands only while the covered code and the check's definition are unchanged (Tensile §8). Nobody assumes a
receipt survived a move; `tn status` says. Receipts never conflict: each file is named by its content's hash and is
never edited (map, "What each move does to a receipt").

| Move | What `tn status` then shows |
|---|---|
| A join onto a zone that has not moved (v5.5 §5 step 3) | The same tree: everything the request proved stays proven |
| A join after a rebase (v5.5 §5 step 2) | Unproven: the checks whose covered code the zone's newer commits changed. Proven: the rest. G1 again runs only the unproven ones |
| The zone's squash (v5.5 §7 step 1) | The same tree as the zone's last commit: proven as the zone was |
| A squash that holds a change back (v5.5 §19) | Unproven: the checks covering the held-back paths. G8 names them and G9 runs them; the hold-back is not held for them |
| A zone moved onto a new origin (v5.5 §9 step 3) | Unproven: the zone checks whose cover the new origin changed. G4 runs again (v5.5 §6 step 5), and receipts answer the rest |
| A merge that leaves two receipts on one check and platform, one `proven` and one `failed` | `disputed` (Tensile §9), counted as not proven at G8. G9 settles it with a whole run |
| A batch made smaller after a G7 failure | Section 3 |

## 7. What the maps answered, and what is still to be built

1. **A receipts-only commit under Mortar.** Designer-Mortar answered on 2026-11-22 (#10317; Mortar's gap G8, S-227;
   `team-mortar/design/Designer-Mortar/ledger/reports/M9-jj-to-mr-map.md`, "Receipts written in a zone folder or the
   integration folder").
   - **The verb:** one harness verb does both commits. Its working name is `mr commit-files <path>... [--message
     <text>]`; the final name comes from Mortar's cli order.
   - **G4:** in the zone folder, it commits the named paths onto `zone/<z>` under the zone's join lock. Off the zone's
     tip it refuses, so `mr folder refresh` comes first.
   - **G7:** in the integration folder, it commits onto integration under the land lock. It works only in the landing
     state, through the op's own intent, so the guard allows it. `mr back-out` drops it with the rest of the landing.
   - **When:** it is built after Mortar 0.3.0. Until then a team on Mortar cannot take Tensile's records, and no team
     can be on Mortar before milestone 7 in any case.
   - **G9's receipts** (the map's gaps table; Designer-Mortar, S-230, #10330): they wait outside the integration
     folder, as a file set the landing script holds. They are applied after `mr land` and taken by `mr commit-files`
     with G7's (section 2, G9).
2. **Tensile's write-back** (map note S). Its gap is owned by tensile's receipts and cli lanes, inside Tensile's
   milestone 3. It has two parts:
   - `tn run` writes a store receipt that answers this code into `validation/tensile/`, answers from it, and runs
     nothing, as Tensile §7 says;
   - a `--json` member marking such a check (for example `"in_store_only": true`). Today the mark is only in the
     reason's text.

   Until both land, section 3 carries nothing. This does not block the first team.
3. **Signing:** answered (Designer-Tensile, S-104, #10336), then changed by Bob's ruling of 2026-11-23 (tensile
   #1620; Designer-Tensile's `D-signing-tn.md`, creator #14206): tn signs, and the key is a password-encrypted file in
   the platform's config folder, not a Keychain item. It is written into 5.5. Three parts are still to be done: tn's
   `--sign` and `tn key new` (Tensile's milestone 4), the signer, which codeteam-jj builds, and the key, which Bob
   makes.
4. **The starter check file for Python with pytest:** answered (Designer-Tensile's `M3-starter-check-files.md` §2,
   #10336). Section 1 has its naming rule and section 5 its settings.
5. **`--reach`** (map note Q). Tensile builds it with Tessera, in its milestone 4. This does not block the first team.

Each answer lands as a change to this file.

## 8. Decided here

Designer-CodeteamJJ, 2026-11-22. Each decision fills a gap the objective and Tensile's spec leave to the harness.

1. **G4's receipts are a receipts-only commit on the zone, made before G3's hold is lifted.**
   - Why: the squash then carries the zone's proof, and no join can slip between the run and the commit.
   - Not chosen: running the zone checks again on the squash. That is a run on code already proven (Tensile §8).
   - Not chosen: leaving G4's receipts out of history. `tn proven` of the published commit could not see them.
2. **G7's receipts are one receipts-only commit on integration before G8.**
   - Why: the published commit proves itself (Tensile §12).
   - Not chosen: a landing-tool cut after the publish. It publishes a commit without its proof, and adds a second
     publish.
3. **G9's receipts, removals included, ride the next batch's receipts commit.** Until then they wait as a file set
   outside the integration folder (S-230).
   - Not chosen: waiting in the integration folder. An untracked file there can stall `mr land`, `back-out` and
     `publish`.
   - Not chosen: a publish of their own. It adds a publish with no code in it.
   - Not chosen: keeping them on the host. They would be lost to every other clone.
4. **Integration checks are picked by v5.5's own reach (D615), zone by zone.** When `--reach` comes, it may be used
   only at the integration level. Unit and zone checks are proven by whole runs.
5. **A smaller batch carries nothing until Tensile's write-back is built.** After that, it carries the whole-run
   receipts that still answer (section 3).
   - Not chosen: carrying through today's `tn run`. It would run the checks, and that is a second G7.
   - Not chosen: a second G7. Bob's words rule it out.
6. **The whole-run budget counts tn's `"answered": false`, not receipts in commits** (map row 19).
   - Why: a replaced receipt leaves the working copy before any commit, so a count of committed receipts falls short.
7. **The signer's run is not sealed, for now.**
   - Why: `--sealed` (S-104 leaves it to the harness) costs a copy and a cold build at every landing, which is heavy
     for the compiled teams.
   - The limit this leaves: an edit made in the integration folder and undone during the run is not seen by tn's
     before and after hashes (Tensile §8), and is in no squash, so Kong's review does not see it either (Nagatha,
     spec-tatertot-stage5#9). The signer would sign a run of code nobody reviewed. An edit left in place is seen
     (5.5, "What it does not stop").
   - Whether signed checks run `--sealed` is Bob's call, to be made before any team marks a check `signed`. Sealed
     can be turned on for one team, and G8 then adds `--sealed`.
   - Not chosen: claiming that Kong's review of the squash guards this case. The signer runs after that review.
