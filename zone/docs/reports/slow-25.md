# slow#25: zonetool's G4 ran 20.0 min of tests

Root-cause investigation for zonetool, 2026-11-28, read-only, from records. Follow-up slow#25: zonetool's G4 at
8510d654 ran 1202 s (20.0 min) against the 15 min limit (900 s). This report changes no test, no code and no rule.
No test was run for it. The figures come from the G4 record and log and from earlier records of the same leg, all
under /Users/bob/devlop/team-codeteam-jj/zwt/zonetool/ (`.test-record-<id>.json` and `.log`).

## Short answer
The 20 min is the same zonetool tests as before, run on a machine about six times busier, plus 42 new tests that add
about 244 s at that load. None of land's tests ran in this leg. G4 ran at load 162.1 on 18 CPUs and used 227.8 CPU s,
so it was busy 19% of its elapsed time; the last earlier record of the same leg ran 178 s at load 24.0.

## 1. Where the 1202 s went
G4 record .test-record-27daba600afc.json: commit 8510d654, started 17:24:36, 1202 s (G4 log 1212 s). Load 162.1 at
start, 125.7 average, 18 CPUs; 227.8 CPU s, so busy 19% of elapsed. For comparison, the last earlier record of the same
leg, .test-record-3dda86a38708.json (76049fbc, 11-26 22:49): 178 s, load 24.0 at start, 30.1 average, 127.2 CPU s
(71%). A third, 481e0ac82a4c (85813e37): 192 s at load 19.6.

`file_seconds` sums to about 1191 s. The pytest leg over zone/zone_tool/tests/integration took 944.74 s for 276 tests
(log .test-record-27daba600afc.log:842); vitest 51.71 s (:863); the 13 shell legs 197.5 s. The fifteen slowest (s now
/ s on 11-26):

| # | File | s now / s on 11-26 |
|---|---|---|
| 1 | test_zone_tool_ccjin_team.py (new, 25 tests) | 214.18 / none |
| 2 | test_commit_record.py | 171.41 / 53.12 |
| 3 | test_zone_tool_guard_paths.py | 118.63 / 14.13 |
| 4 | test_zone_review_findings.py (test_concurrent_review_writers 61.01 vs 2.12; file unchanged) | 86.45 / 4.80 |
| 5 | test_zone_tool_check_cmd.py | 85.30 / 8.57 |
| 6 | test_zone_tool_no_tests_run.py | 58.38 / 12.50 |
| 7 | zone/tests/integration/test_land_v55_zit_vitest.py | 49.76 / 7.62 |
| 8 | test_zone_tool_fail_rerun.py | 47.32 / 7.88 |
| 9 | test_zone_tool_fallback_tree_busy.py | 45.44 / 13.08 |
| 10 | test_zone_tool_kind_legs.py | 37.55 / 10.55 |
| 11 | zone-tool-scope.sh | 36.3 / 9.0 |
| 12 | test_zone_tool_stale_folder.py (new, 6 tests) | 30.25 / none |
| 13 | zone-check-dir-scope.sh | 24.3 / 3.4 |
| 14 | zone-tool-guards.sh | 21.9 / 2.2 |
| 15 | test_zone_tool_fallback_cached.py | 20.57 / 3.66 |

No folder is given for the test_*.py files: they are in zone/zone_tool/tests/integration/. The .sh files are under
zone/tests/integration/.

## 2. Owners
All 15 are zonetool's (teams/codeteam-jj.toml:268-280: `zone/zone*` at :271, test_land_v55_zit_vitest.py at :273,
`zone/tests/integration/zone-*` at :274). DIR=. means the lane's own paths (CODETEAM_OWNS) in group integration
(zone/zone_tool/cmd_test_one.py:46-52): 16 legs (log :3, :7, :844, :865-1112). No land-v55-*.py ran: those are land's
(manifest :124). The land figures the lead quoted came from land's own leg (zwt/land/.test-record-db7b78055a46.json,
44f45e25, 3233 s, load 74.3: land-v55-sets-join-g1.py 234.7 s); no record shows 321 s.

## 3. What changed since slow-13
- **Selection.** slow-13's step was the old single zone lane's run over `zone` (482 s), led by land tests. zonetool's
  G4 leg now picks only zonetool's owned paths; none of slow-13's top ten run here.
- **New tests since 11-26: 234 -> 276** (old log :716, new log :842). `git diff --stat 76049fbc 8510d654 --
  zone/zone_tool/tests/integration` shows:
  - test_zone_tool_ccjin_team.py: 25 tests, 214 s (8a71f013, grown at 7758cfa9, 044700e3 and b24c78b8). Every test
    uses `jin_team`, which runs the real ccjin binary (conftest.py:26-88).
  - test_zone_tool_stale_folder.py: 6 tests, 30 s (7d59a1aa).
  - test_zone_tool_buildq_launch.py: 11 tests, about 0 s (3010c2c6).
  - conftest.py fixtures.
- **Load.** The unchanged files took 178 s on 11-26 and about 946 s now (about 5.3x), at about 6x the load and a
  quarter of the CPU share. That is about 79% of the 20 min. 76049fbc is not an ancestor of 8510d654 (jj rewrote
  history), so the two trees were compared directly.

## 4. Options
| Option | What it saves | Cost | Owner |
|---|---|---|---|
| A. Run G4 on a less loaded machine | At 11-26's load, about 420 s with the new tests | None to the tests | land (runs zit), buildq (when jobs may start under load) |
| B. test_zone_tool_ccjin_team.py: use `fake_jin_team` (conftest.py:91-130) where real ccjin is not needed, or build `jin_team` once per module | Part of its 214 s | Risk of losing the real-ccjin proof | zonetool |
| C. test_commit_record.py: one git seed per module, copied per test (slow-8 option C) | Part of its 171 s | One zonetool work order | zonetool |
| D. test_concurrent_review_writers: find why it waits 2 s -> 61 s under load | Up to about 59 s | One zonetool work order | zonetool |
| E. Whether a run at load 162 on 18 CPUs should count against the 15 min limit as it stands | Changes the measure, not the tests | A question for Bob | designer, then Bob |

B, C and D together would not reliably save the 302 s needed at this load. A, or Bob's answer on E, decides it. We
propose no rule change: the designer reviews this report and takes E to Bob if needed.
