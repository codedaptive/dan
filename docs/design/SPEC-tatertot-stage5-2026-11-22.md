# Tatertot Stage 5: Tensile takes the test record (the mechanics)

Designer-CodeteamJJ, 2026-11-22, for Bob's #10293 (plan `~/dev_docs/forge-design/27-PLAN-tools-in-use-2026-11-22.md`,
section 4.3). The items and what each is done by are objective tatertot's Stage 5
(`~/dev_docs/forge-design/12-OBJECTIVE-tatertot.md`, "Stage 5"). What Tensile does is its own spec
(`~/dev_docs/forge-design/SPEC-tensile-2026-11-20.md`, cited here as "Tensile §n"). The gates are branch flow v5.5's
(`SPEC-branch-flow-v5.5.md`, cited as "v5.5 §n"). This file rules only what those leave open: which check runs at
each gate, where each gate's receipts are written, how they reach the published commit, and what each record carries.

**When.** The preparation is now. The switch of the records waits until milestone 15 and the rest of Stage 6 are done
(6.2, 6.1(c), 6.6). Bob, 2026-11-21, #8266, Q-stage5-after-tessera (a). The switch also needs `tn` released and
installed here.

**Order of teams.** First a throwaway team, by push-up. Then tensile, once its `tensile.toml` declares its unit, zone
and integration checks. Then mortar, then temperare. Each change to a gate is proven the way the objective says.

**Nothing here holds a publish.** At G8 the landing asks `tn proven`, records the answer and publishes (Bob,
2026-11-19: "Never hold, refuse or send back work on a rule alone"). A check left unproven runs at G9 (section 3).

Section 7 lists the points that wait on Designer-Tensile's map and on Designer-Mortar's answer (plan section 5).

## 1. The checks a team declares

The team's `tensile.toml` declares one level for each kind of test in rule 11:
- `unit`: the ZUTs.
- `zone`: the ZITs.
- `integration`: the RITs.
- `validation`: the drive.

A check of kind `command` at level `unit` holds the type check, so "type-check first" (5.1) is a check like any
other.

A unit or zone check covers its zone's paths, by `"package"` or by declared paths (Tensile §8). It never covers the
whole repository, because a receipt for the whole repository goes stale on any change anywhere.

**Proof by reach.** Tensile leaves to the harness which level may be proven by reach (Tensile §17). Reach counts
only for `integration`, at G7 and G8. This is v5.5 §8 step 2 as Bob ruled it (D615, creator #8297): "integration
tests only the changed kit and the kits that touch it, never every kit". Unit and zone checks are proven only by
whole runs.

## 2. Each gate

| Gate | Folder | What runs | Where its receipts are written | How they reach the published commit |
|---|---|---|---|---|
| G1 (v5.5 §4 step 3) | RWT | `tn run --level unit <changed paths>`, which selects the checks at or under those paths. After a failure, `tn run <check> --failed`, then the whole check | The RWT's working copy | Saved into the request's commits like any edit (jj snapshots the working copy; `mr save` under Mortar). The join carries them to the zone and the squash carries them on (Tensile §17, "With Mortar") |
| G2 (v5.5 §4 step 4) | none | The reviewer reads `tn status` and `tn show`. A finding follows 5.3 (section 4) | none | none |
| G3, join (v5.5 §5) | RWT | After a rebase, `tn status` names what the move left unproven. G1 runs again as `tn run`, and the checks the move left alone are answered by their receipts | As G1 | As G1 |
| G4 (v5.5 §6) | ZWT | `tn run --level zone` | The ZWT's working-copy commit, on top of the zone | After the pass, and before the hold on G3 is lifted, the coordinator commits the receipts on the zone as one receipts-only commit. Under jj: `jj describe -m "receipts: G4"`, then `jj bookmark move <zone> --to @`. Under Mortar: `mr commit-files` under the zone's join lock (section 7, item 1). The zone's squash then holds them |
| The squash (v5.5 §7 step 1) | none | Nothing runs. A squash leaves the covered code as it was, so it stays proven and carries its receipts (Tensile §8, "A new commit, a rebase or a squash that leaves the covered code the same": no run) | none | Inside the squash |
| G5 (v5.5 §7 step 3) | none | Kong reads the squash. `validation/tensile/** -diff` keeps receipts out of the diff he reads (Tensile §7, "Out of review"). His code-wrong findings follow 5.3 | none | none |
| G6, G7 (v5.5 §8 steps 1-3) | integration | After the merges, `tn run --level integration --reach <origin>`, which runs the tests that reach the batch's changes | The integration folder's working copy | The landing script commits them, together with any G9 receipts waiting (G9 row), as one receipts-only commit on integration before G8. Under jj: `jj describe` of the folder's working-copy commit, then `jj bookmark move integration --to @`. Under Mortar: `mr commit-files` under the land lock (section 7, item 1) |
| G8 (v5.5 §8 step 4) | integration | `tn proven <integration> --reach-ok --json`. The answer goes in the landing record, check by check, and the publish goes ahead whatever it says | none | The published commit is the receipts commit, so the published commit proves itself (Tensile §12, "At landing") |
| G9 (v5.5 §10) | the validation host's clone | The validation level, plus every check that `tn proven <origin>` calls unproven or disputed. This is the rule v5.5 §10 step 3 already gives | The host's clone | `codeteam-land` fetches them as it fetches the run's result today (Tensile §17, the validation host row). They wait in the integration folder and ride the next batch's receipts commit. Until a batch lands, nothing needs them: they answer only a later `tn proven` |

**Why a receipts-only commit costs nothing.** Receipts are outside every cover (Tensile §7: "Adding a receipt never
changes what any check covers"). So the commit changes no check's key, needs no G1 or G4 run, and keeps Kong's
approval. The approval is kept because the commit falls outside the squash: a G4 receipts commit sits on the zone
before the squash is made, and a G7 receipts commit sits on integration after it.

## 3. A batch made smaller at G7

v5.5 §8 step 3 stands as Bob wrote it: the failing squash goes back, integration returns to origin, the rest of the
batch is merged again, and "the rest lands through G8". There is no second G7.

The first G7 run's receipts were made for the whole batch's tree, and the store still holds them (Tensile §7). A G7
receipt is of one of two kinds, and only the first kind answers a `tn run` (Tensile §8 and §13).
- **Whole-run receipts.** These come from a check that G7 ran whole, as `--reach` does when it cannot narrow (Tensile
  §13). One still answers a `tn run` wherever the smaller tree's covered code is the same.
- **Reach receipts.** These never answer a `tn run`. They count only through `tn proven --reach-ok` at G8, and only
  while the covered code is unchanged and the receipt is in the commit (Tensile §13).

1. After the merge again, the script asks `tn status --level integration --json` in the integration folder. Whether
   that answer marks the checks a store receipt answers is still open (section 7, item 2).
2. For each check that a stored whole-run receipt answers for the new tree, the script runs `tn run <check>`. That
   writes the receipt into `validation/tensile/` without running the check: Tensile §7 says `tn run` "writes that
   file into the directory before it answers".
3. A reach receipt reaches the smaller tree's commit only through a Tensile operation that writes it without running
   anything (section 7, item 2). Until Tensile has one, the checks those receipts proved are unproven at G8.
4. The script never calls `tn run` on a check that no whole-run receipt answers. That would be a second G7.
5. Every check left unproven is named in the landing record at G8, and G9 runs it (section 2).

## 4. The items

### 5.1 The record moves to `tn`

`zone-tool test`, `test-status`, `covered` and `commit-record` give way to `tn run`, `tn status` and `tn proven`. The
gates call `tn` as section 2 says.

zone-tool's own rules stay, and read receipts (objective 5.1; Tensile §17: "They read receipts; they are not in the
tool"):
- **Type-check first:** the lead runs the `command` check at level `unit` before the others.
- **The budget of whole runs, and the coordinator's grant:** counted from the whole-run receipts in the request's
  commits.
- **The failing tests alone before the whole zone:** `tn run <check> --failed`, then the whole check.

`.test-record.json` and `zone-test-commits.jsonl` stop being written for a team on Tensile. The landing reads
`tn proven` in their place.

**Done when** (objective): landing asks `tn proven` of the tree it is about to publish; a run made in a request folder
is not made again in the zone folder for the same code; and runs repeated on unchanged code are counted before and
after the switch.

### 5.2 The test-runner seat goes

The lead runs `tn run` itself and reads its short report. The role files that start the test runner (the catalog's,
installed by `creator`) drop the seat for a team on Tensile. Designer-CodeteamJJ tells `creator` when a team is
ready (plan section 6, item 2). v5.5 keeps its test writer (objective 5.2).

**Done when:** the seat is gone from that team's role files, and the tokens a request spends on test runs are counted
before and after.

### 5.3 A code-wrong finding names its receipt

A finding that says the code does the wrong thing carries one field, `receipt`. Its value is either the id of the
receipt that shows the fault, or `none`, meaning no run shows it. A finding with `none` is still a finding (objective
5.3).

The field is recorded with the finding (`codeteam-land finding`, and Kong's and Nagatha's records). The findings
count (tatertot 1.2) counts each kind.

**Done when:** the landing records carry the field, and the count of each kind is known.

### 5.4 A squash's landing record names its receipts

At G6, before its merge, the landing records for each squash the result of `tn proven <squash> --json`: for each
check, its kind, level, verdict and receipt id. The kind is the grade of the evidence (Tensile §9), and no separate
grade is kept. The batch's G8 answer (section 2) is recorded beside it.

**Done when:** a landed squash's record lists them.

### 5.5 Receipts for the record are signed

A check that counts for the record is marked `signed`. Only the step that runs checks for the record signs, with a
key held outside every agent's process tree. The public half is `validation/tensile.pub` (Tensile §7, guard 4). Which
step runs signed checks, and where its key sits, is section 7, item 3.

**Done when** (objective): `tn proven` passes at landing on a check marked `signed`, and a receipt an agent made up
does not.

## 5. A team that takes Tensile

- **`root_files`:** `tensile.toml`, `validation` and `.gitattributes`, so every folder holds them, as tensile's own
  manifest has them (Tensile §7, "Sparse folders").
- **Walls:** `validation/tensile/` is writable inside every zone's walls.
- **Guard:** only `tn` writes under `validation/tensile/`. Tensile leaves that rule to the harness (Tensile §7,
  guard 3); the zone guard holds it for a team on Tensile.
- **Proof:** each wiring is proven by a push-up on a throwaway team, then on one real team.

## 6. What `tn status` shows after each move

A proof stands only while the covered code and the check's definition are unchanged (Tensile §8). Nobody assumes a
receipt survived a move; `tn status` says.

| Move | What `tn status` then shows |
|---|---|
| A join onto a zone that has not moved (v5.5 §5 step 3) | The same tree: everything the request proved stays proven |
| A join after a rebase (v5.5 §5 step 2) | Unproven: the checks whose covered code the zone's newer commits changed. Proven: the rest. G1 again runs only the unproven ones |
| The zone's squash (v5.5 §7 step 1) | The same tree as the zone's last commit: proven as the zone was |
| A squash that holds a change back (v5.5 §19) | Unproven: the checks covering the held-back paths. G8 names them and G9 runs them; the hold-back is not held for them |
| A zone moved onto a new origin (v5.5 §9 step 3) | Unproven: the zone checks whose cover the new origin changed. G4 runs again (v5.5 §6 step 5), and receipts answer the rest |
| A merge that leaves two receipts on one check and platform, one `proven` and one `failed` | `disputed` (Tensile §9), counted as not proven at G8. G9 settles it with a whole run |

## 7. Waiting on the maps

1. **A receipts-only commit under Mortar: answered, to be built.** Designer-Mortar answered on 2026-11-22 (#10317;
   Mortar's gap G8, S-227; `team-mortar/design/Designer-Mortar/ledger/reports/M9-jj-to-mr-map.md`, "Receipts written
   in a zone folder or the integration folder"). One harness verb does both commits. Its working name is
   `mr commit-files <path>... [--message <text>]`, and the final name comes from Mortar's cli order.
   - **G4:** in the zone folder, it commits the named paths onto `zone/<z>` under the zone's join lock. Off the
     zone's tip it refuses; `mr folder refresh` comes first.
   - **G7 and G9:** in the integration folder, it commits onto integration under the land lock, in the landing state
     only, through the op's own intent so the guard allows it. `mr back-out` drops it with the rest of the landing.

   It is built after Mortar 0.3.0. Until it is, a team on Mortar cannot take Tensile's records; that cannot happen
   before milestone 7 in any case.
2. **Tensile's map** (Designer-Tensile, plan section 5, Tensile item 3). It has to confirm each row of section 2. It
   also has to answer two questions from section 3:
   - Does `tn status --json` mark a check that a stored whole-run receipt answers (Tensile §7: it "says a run will
     bring the receipt back")? If it does not, Tensile needs a verb that writes such receipts into the directory
     without running anything.
   - Can Tensile write a stored reach receipt into the directory without running anything, where the covered code is
     unchanged? `tn run` cannot do it, because a reach receipt never answers a run (Tensile §13).
3. **Signing** (Tensile item 6). Which step runs the checks marked `signed`, and where the key sits outside every
   agent's process tree.
4. **The starter check file for Python with pytest** (Tensile item 5), for codeteam-jj's own repository.

Each answer lands as a change to this file.

## 8. Decided here

Designer-CodeteamJJ, 2026-11-22. Each decision fills a gap the objective and Tensile's spec leave to the harness.

1. **G4's receipts are a receipts-only commit on the zone, made before G3's hold is lifted.**
   - Why: the squash then carries the zone's proof, and no join can slip between the run and the commit.
   - Not chosen: running the zone checks again on the squash. That is a run on code already proven (Tensile §8).
   - Not chosen: leaving G4's receipts out of history. `tn proven` of the published commit could not see them.
2. **G7's receipts are one receipts-only commit on integration before G8.**
   - Why: the published commit proves itself (Tensile §12).
   - Not chosen: a landing-tool cut after the publish. That publishes a commit without its proof, and adds a second
     publish.
3. **G9's receipts ride the next batch's receipts commit.**
   - Not chosen: a publish of their own. It adds a publish with no code in it.
   - Not chosen: keeping them on the host. They would be lost to every other clone.
4. **Reach counts only at the integration level** (D615). Unit and zone checks are proven by whole runs.
5. **A smaller batch carries the whole-run receipts that still answer** (section 3). Reach receipts carry only once
   Tensile can write them without running (section 7, item 2). Until then, their checks run at G9.
   - Not chosen: dropping the whole-run receipts, which costs a G9 run for each.
   - Not chosen: a second G7, which Bob's words rule out.
