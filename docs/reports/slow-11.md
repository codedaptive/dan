# slow#11: why agent-a702af7e's Stage 5 recheck ran 16.3 min (Coord-cli, 2026-11-17)

Order: ledger/orders/slow-11-report.md. Read-only by request lead a9960c01. No tests were run, nothing was measured
and no code was changed. Every count below was taken from the records, not from a lead's or tool's summary.

**In one line:** Stage 5 ran exactly the two test steps Stage 2 ran: cli's lane test, and the whole of
tests/integration. The whole folder ran because the change's test file, tests/runtime/test_preflight_lookup.py, is
named by no tracked file, so `reaching_tests` returns None, which means "run the whole folder" (the same rule as
docs/reports/slow-10.md, "3. Top costs", item D). No orc test ran: "zone orc's" is the slow-flag's label for
tests/integration, a folder that no lane owns. The same two test steps ran at both stages, but the root test
inventory changed: tests/integration gained test_cli_and_land_link_team_skills_match_expected.py between them (root
scripts 58 → 59, pytest 86 → 88 tests). The run time grew from 707 s at Stage 2 to 980 s at Stage 5. 172 s of
that was the cli step, whose tests did not change, and 101 s was tests/integration, which had the added file. The
records do not say why either step grew.

## Which code ran
- **The landing tool** was production codeteam **b36519e**. The recheck runner restarted onto b36519e at 14:17:03, and
  next restarted (onto d200a6f) at 15:11:45, *after* this recheck finished (land/recheck-run.log:39-40).
  Production's file:lines below are cited at b36519e (`git show b36519e:<path>` in ~/devlop/codeteam).
- **The fork's share/codeteam_reaching_tests.py** is byte-identical to b36519e's (md5 674c6aff…).
- **The extracts.** I extracted the trees at d9ef2357 (Stage 2's tip) and c60ba1ad9d (Stage 5's M) with
  `git archive | tar` into /tmp/slow11/tree-*. I ran b36519e's reaching_tests on them read-only, through
  /tmp/slow11/code/probe.py and probe2.py, with `git ls-files` swapped for a saved `git ls-tree` of the same commit.
  These probes run the selector, not a test.

## A correction to the order
"Its first parent was 2042ec40" is not right for the landing commit. **c60ba1ad's parents are 55645bf4** (aecbe616,
the zone landing) **and d9ef2357** (the work order's tip). 2042ec40 is the parent of the work order's own first commit,
0c4b1fc5. The landed record's B (`base`) is 94d10cb2. Between B and M, seven landings went in on the first-parent
line:

| Commit | Work order (zone) |
|---|---|
| 2042ec40 | a6756aee (cli) |
| 79863991 | aba3d195 (cli) |
| 46d7a2c3 | spec-batch-landing (orc) |
| 45b31c4b | spec-no-public-step (orc) |
| 3810ffd5 | link-team-skills-rit (orc) |
| 70a63ab3 | lane-caps-mortar-temperare (orc) |
| 55645bf4 | aecbe616 (zone) |

## Measurements and Causes

### 1. Which tests ran at Stage 5, and why each was chosen
**The record.** land/integration-results.jsonl:207 holds the recheck at M c60ba1ad9d. It ran 19 compile steps (all
pass, 0.4-0.6 s each) and then two test steps:

| Step | Run s | Queue job | Record (land/itest) |
|---|---|---|---|
| tests cli (its lane's test) | 460 | 20261117-150304-fafcd1 | .test-record-3adb26b84d11 (181.9 CPU-s, load 74.0 at start) |
| integration tests (tests/integration) | 520 | 20261117-150304-0ba3e0 | .test-record-5cdab520777b (128.4 CPU-s, load 74.0) |

- 460 + 520 = 980 s, the slow#11 `total_s` (land/slow-tests.json). The two steps started in the same second, so
  Stage 5's wall time was about 520 s (row time 15:02:49, done 15:11:45). R-26 adds up each step's own run time.
- **The recheck line's rules.**
  - A recheck row is written only when an intervening landing touches a code file in the work order's reached zones
    (`landing_recheck`, codeteam-land:3556-3567, and `overlapping`, :653-660).
  - The row's `overlapping` names a6756aee and aba3d195. aba3d195 changed bin/codeteam, a cli file, after B, so the
    recheck was due.
  - a6756aee (2042ec40) was already in the work order's tree. It is listed anyway because `intervening_landings`
    (:3482) checks ancestry against B, not against the tip. That changed nothing here: aba3d195 alone triggers the
    recheck.
  - **The overlap set does not choose the tests.** `recheck_result` (:4516-4523) builds its steps with
    `recheck_steps(team, tree, row["zones"], row["files"])`, which calls the same `zone_steps` as Stage 2
    (share/codeteam_zone_steps.py:16-40). `overlapping` is used only in the result row and in a finding's text
    (:4436-4456).
- **The zones step: reached_zone_steps in mode (a).**
  - The manifest's `[land] rit_selector = 'rit_'` turns on mode (a), and the row's zones are cli and v2.
  - The changed non-doc files are both cli's, so cli runs its ZIT group: its lane test with group integration
    (codeteam_zone_steps.py:25-30, codeteam_reached_zone_steps.py:10-15).
  - v2 is reached through its `deps = ['cli', 'zone']`, so it gets `rit_steps`. v2 has no lane `test`, so the steps
    come from `rit_roots` (codeteam_rit_steps.py:27-32). Those gave no step: the result row has no `rits v2` entry.
- **The tests/integration step.**
  - `repo_integration_steps` → `repo_test_steps` (:1704-1731) → `reaching_tests`.
  - The record's key is `repo tests/integration test-group=integration`, with no ` only=`, so the whole folder ran.
  - Its command runs `pytest -q tests/integration` and then 40 other scripts. I counted 59 top-level scripts at
    c60ba1ad: 19 pytest files and 40 others.
  - The log shows `88 passed in 314.17s` for the pytest part.
- **What reaching_tests does with this change** (probe.py at c60ba1ad9d; the same at d9ef2357):

  | Files given | Selected |
  |---|---|
  | both changed files | None, the whole folder |
  | bin/land_v55/session/preflight_lookup.py alone | 1 script: tests/integration/quiet_seed.py |
  | tests/runtime/test_preflight_lookup.py alone | None, the whole folder |

  - **Why** (probe2.py): no tracked file names tests/runtime/test_preflight_lookup.py. That trips
    codeteam_reaching_tests.py:86-87, `any(not namers[f] and f not in tests …) → None`.
  - preflight_lookup.py's only namer is that test file. quiet_seed.py is the folder's one always-run script: it names
    nothing tracked (:82-83).

### 2. Why "orc's" tests
- **None of the three suspects.**
  - Not the recheck overlap set, which picks no tests (section 1).
  - Not a namer edge to bin/codeteam: the probe shows preflight_lookup.py reaches only quiet_seed.py.
  - Not an orc lane test: no orc step ran.
- **Where "zone orc's" comes from.** The message labels the slowest step with `step_owner`, which returns the zone that
  owns the folder, `or "orc"` (codeteam-land:1351-1355).
  - teams/codeteam-jj.toml has three lanes, v2, cli and zone, and none owns tests/integration.
  - `orchestrator_owns` lists tests/integration, so orc is the folder's owner in that sense. The label means "the
    repo's integration folder", not orc's ZITs.
  - `followup_zone` (:1396) then sent the follow-up to cli, the work order's own zone, because orc holds no changed
    file.
- **The step does run for every non-docs work order (D319, roles/zone-land.md:25), but not the whole folder.** Since
  D491, reaching_tests narrows it. In the build queue (all its tests/integration jobs since 09:05 on 11-17;
  /tmp/slow11/code/itest_keys.py):
  - **Narrowed:** 6 jobs ran `only=quiet_seed.py` plus at most one named test, in 1-4 s: cli-owns-moved-tests,
    own-e2e-unit-path, cli-owns-drop-skills-track, link-team-skills-rit, and two itest rechecks.
  - **Whole:** 17 jobs ran the whole folder in 356-520 s. This work order is two of them: 0ac4d5 at Stage 2 (419 s)
    and 0ba3e0 at Stage 5 (520 s).
- **So the whole-folder half comes from this change's file list, through the reaching_tests rule.** Without the test
  file it would have been one script.

### 3. The cli step: Stage 2 288 s, Stage 5 460 s. What grew?
Job files, run/queue/20261117-145237-ddaef1 for Stage 2 and 20261117-150304-fafcd1 for Stage 5:

| Part (from the job's log) | Stage 2 (tree d9ef2357) | Stage 5 (M c60ba1ad9d) |
|---|---|---|
| pytest tests/runtime, integration by name | 86 selected, 605 deselected, 141.22 s | 86 selected, 605 deselected, 261.64 s |
| question-tool.py, then run.sh (`== 314 passed`) | about 147 s | about 198 s |
| whole step | 288.4 s | 460.0 s |
| tests/integration pytest | 86 passed in 187.57 s | 88 passed in 314.17 s |
| tests/integration, the 40 other scripts | about 231 s | about 206 s |
| tests/integration, whole step | 418.6 s | 519.9 s |

- **The cli step's test set did not grow; tests/integration's grew by one file.**
  - Across the two trees, the cli step's inputs differ only in text, all from 79863991 (aba3d195):
    - bin/codeteam's LAND_ORC_BULLETS/landing_promotion text and its text test,
      tests/runtime/test_v55_orc_landing_text.py;
    - ten role templates, which tests/run.sh reads when it checks the rendered team roles:
      roles/assistants/kong.md, kong-land.md, kong-v55.md, nagatha.md, nagatha-land.md, nagatha-v55.md, perkins.md,
      perkins-land.md, roles/zone-land.md and roles/zone-v55.md (`git show --stat 79863991`).

    None of these adds or removes a test.
  - tests/run.sh and tests/runtime/integration are identical.
  - tests/integration gained one file, test_cli_and_land_link_team_skills_match_expected.py (the +2 tests). Its own
    narrowed job at 3810ffd5 ran in 3 s with quiet_seed.py.
- **What grew is time per test.** The pytest parts took 1.85x (cli) and 1.67x (tests/integration) longer, while the
  40 non-pytest scripts were 25 s faster.
- **In both stages the two steps ran side by side**, each pair starting in the same second.
  - Stage 5's records show load 74.0 at start.
  - Stage 2's own records were in the work order's tree, which was removed at landing, so its CPU-s and load are
    gone. An aimodel record started in the same second as Stage 2 (14:52:42) shows load 44.0.
  - The queue held fewer jobs during Stage 5: an average of 5.7 running against 7.5 during Stage 2
    (/tmp/slow11/code/overlap.py).
  - **Open:** the records cannot say why the cli step's unchanged tests took 85% longer, nor why tests/integration's
    pytest part, now with two more tests, took 67% longer. Load is context, never the cause
    (rule 11), and the queue's own count points the other way. Answering it needs a measurement (see the hand-back).
- **Against slow-10.** I did not check the order's "262-397 s" figure, and I don't cite it. My own count from
  landed.log and integration-results.jsonl (/tmp/slow11/code/series.py), for cli landings from df7a7c45 (02:05 on
  11-17, the first under 300 s after slow-10's 581-811 s runs):
  - Stage 2's cli step ran **199-372 s** over 10 landings; this work order's 288 s is mid-range.
  - Stage 5's cli step ran **219-347 s** over the 7 earlier rechecks; this work order's **460 s** is the highest.
  - tests/integration ran 309-440 s at Stage 2 and 319-417 s at Stage 5 over the same landings. This work order's
    Stage 5 520 s is second only to 524 s at 1b3a0886 (11-16) since noon on 11-16.

### 4. The same cause as slow#10, or a new one?
- **The same rule, a narrower trigger.** docs/reports/slow-10.md ("3. Top costs", item D) found
  reaching_tests.py:86-87 returning None for unnamed changed files. Its list included
  tests/runtime/test_check_names.py and test_picks_a_case.py. Here a single file does it:
  tests/runtime/test_preflight_lookup.py, a ZUT that no integration script could ever reach.
- **slow#10's other causes are not at work.** The cli step ran 288-460 s, not 581-811 s, so the shared real run and
  the literal names have held.
- **Fixed cost per landing, by rule:**
  - cli's lane test for any change owning a cli file (mode (a)): 199-460 s in the window above;
  - tests/integration's quiet_seed.py: about 1-4 s.
- **Caused by this change:** the whole tests/integration folder, 419 s at Stage 2 and 520 s at Stage 5, through the
  unnamed test file.
- **Neither:** the 273 s by which Stage 5 ran longer than Stage 2. 172 s of it was the cli step, on the same tests.
  101 s was tests/integration, which had gained one file (+2 tests; that file's own narrowed job ran in 3 s), so not
  all of that part was on the same tests. At Stage 2's times the recheck
  would have been 707 s, under the 900 s limit.
- I do not claim that every cli landing runs the whole folder. The queue shows it for the cli landings since 09:05
  (a6756aee, aba3d195, ae78972c, a702af7e), and I did not check any older landing's file list.

## Can We Support This?
- **Yes for the whole-folder part, with no rule change.** D491 already says a script reaches what it names. A changed
  file that sits in a zone's own test folder and is named by nothing cannot be reached by a repo integration script.
  Treating it as reaching nothing, instead of "doubt, run all", would have cut this landing's tests/integration step
  from 419/520 s to one script.
- Even then, the cli step alone (199-460 s) plus quiet_seed.py stays under 900 s in every landing counted.
- **The 273 s Stage 2 → Stage 5 growth is not supported by the records** either way (section 3, Open).

## Missing Pieces
1. **reaching_tests: an unnamed test file reaches nothing** (production codeteam's share/codeteam_reaching_tests.py,
   :86-87; no rule change).
   - Exclude changed files that are themselves tests from the "nothing names it → None" doubt. Tests are files in a
     zone's test folders, or matching `test_*.py` / `*_test.py`. Keep the doubt for non-test files (manifests, data).
   - The ZIT gets a case: a changed tests/runtime/test_x.py named by nothing selects only the always-run scripts.
   - Saves 356-520 s per landing whose only unnamed files are tests: here 419 s at Stage 2 and 520 s at Stage 5.
2. **Recheck overlap against the tip, not B** (production codeteam-land `intervening_landings`, :3482; no rule
   change). A landing already in the work order's tree, like a6756aee here, should not count as an overlap.
   - Here it changed nothing, since aba3d195 was a real overlap.
   - Where it is the only overlap, it causes a whole recheck for nothing.
   - Small, and worth checking against the ancestry tests of land-v52-recheck.
3. **Keep Stage 2's records.** Stage 2's .test-record files die with the work order tree. A slow follow-up then
   cannot compare CPU-s or load across stages. Copy them to land/ at landing, the way keep_recheck_logs keeps failing
   logs (production codeteam-land; no rule change).
4. **Measure the Stage 5 slowdown**, only if Bob or the designer wants section 3's Open answered. One filtered,
   timestamped `--durations` run of the 86 cli integration-group tests on a quiet tree, compared with 141 s. That
   needs a go-ahead (the order forbids measuring unless asked).
5. **R-26 counts run seconds summed across steps that ran side by side** (docs/reports/slow-10.md, "3. Top
   costs", item E): 980 s against about 520 s of wall time here. Counting wall time, or the longest parallel step,
   would change R-26 itself. **Needs a rule change; for the designer and Bob.**

## Execution Order
1. Option 1, the reaching_tests test-file exclusion. It removes the whole-folder run, the part this change caused,
   for every landing like it.
2. Option 3, keeping Stage 2's records, so the next follow-up can answer what this one could not.
3. Option 2, overlap against the tip.
4. Option 4, only on a request.
5. Option 5, only on a ruling from Bob.

## Owners and Timing

| Option | Owner | Rule change | Saving (est.) |
|---|---|---|---|
| 1 unnamed test file reaches nothing | production codeteam (Orc-Codeteam), via Orc-Codeteam-jj; the fork's byte-identical copy is owned by no codeteam-jj lane | no | 356-520 s per such landing, at Stage 2 and again at Stage 5 |
| 2 overlap checked against the tip | production codeteam, via Orc-Codeteam-jj | no | a whole recheck (here 980 s run) when the only overlap is already in the tree |
| 3 keep Stage 2 records | production codeteam, via Orc-Codeteam-jj | no | none directly; makes the next report answerable |
| 4 measure the slowdown | cli | no | none; answers section 3's Open |
| 5 R-26 counts wall time | designer, then Bob | **yes (R-26)** | here 980 → about 520 s counted |

Note: the landing tool that runs for codeteam-jj is production codeteam (~/devlop/codeteam), not the fork's
bin/codeteam-land, which lane zone owns. So options 1-3 are production changes, routed by the orchestrator. cli owns
none of the files.

## Records and sources
- land/integration-results.jsonl:207 (the Stage 5 result); land/recheck.jsonl:207 (the recheck row);
  land/slow-tests.json (slow#11); land/wo/agent-a702af7efcaf645f2.landed.json (Stage 2 steps, B, tip);
  landed.log:587; recheck-run.log:39-40; team/general.log:2990, 2994-2995.
- land/itest/.test-record-3adb26b84d11.{json,log} and .test-record-5cdab520777b.{json,log}. Both have commit
  c60ba1ad9d, and the itest tree ran that commit (the recheck checks out M).
- Build queue (~/devlop/codeteam/run/queue): 20261117-145237-ddaef1 and -0ac4d5 (Stage 2);
  20261117-150304-fafcd1 and -0ba3e0 (Stage 5), with their .log files.
- Code: production codeteam b36519e, bin/codeteam-land, share/codeteam_zone_steps.py,
  codeteam_reached_zone_steps.py, codeteam_rit_steps.py and codeteam_reaching_tests.py.
- Probes (read-only, under /tmp/slow11/code): probe.py, probe2.py, series.py, itest_keys.py and overlap.py. The
  extracts are under /tmp/slow11/tree-*.
