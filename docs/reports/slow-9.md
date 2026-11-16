# slow#9: merge-production-1115f ran 17.2 min of Stage 2 tests

Orc-Codeteam-jj, 2026-11-15 21:2x. Follow-up slow#9 (codeteam #3579), opened for zone orc on the orc work order
merge-production-1115f, Stage 2 at commit 2e66a1af (production main f2958b1, D512-D518, merged onto integration
eaa20a62). R-26's limit is 900 s; the four test steps ran 1035 s, 135 s over. This report changes no test, no code
and no rule.

## Why a follow-up opened at all
The slowest step was tests/integration, as on slow#5 (docs/reports/slow-5.md). slow#5 opened 2026-11-14 20:36 and
absorbed 45 repeats; this run came at 21:11 on 11-15, past the 24 h repeat window (D499), so the same cause opened a
new number.

## Where the 1035 s went (land/slow-tests.json, slow#9; each step's record in the work order tree)
| Step | ran s | queued s | CPU s | Load at start (18 CPUs) |
|---|---|---|---|---|
| integration tests (tests/integration) | 448 | 225 | 120.4 | 46.9 |
| tests zone (zone) | 356 | 304 | 113.3 | 69.4 |
| tests cli (its lane's test) | 172 | 141 | 85.8 | 38.4 |
| tests v2 (v2) | 59 | 252 | 29.5 | 52.7 |
| **sum** | **1035** | | | |

ran and queued come from slow#9's `steps`; CPU s and load from the records .test-record-5cdab520777b,
-99c8ee99242d, -3adb26b84d11 and -155515414dd8 (`cpu_seconds`, `load_at_start`, all at commit 2e66a1af).

## Why
- **The merge reaches every zone.** It brings production's changes to v2/ (D516: team_idle.py, patrol.py,
  scheduler.py), zone-tool and codeteam-land (D517), and tests/ (D518), 14 files, +740 -163. Stage 2 rightly runs
  cli, v2 and zone.
- **tests/integration ran the whole folder (448 s)** though the merge adds one file there
  (tests/integration/land-host-reserve.py, +118, D518). This is slow#5's cause, unchanged: the step runs every RIT on
  every landing, where rule 11 runs only the changed kit's interface tests and its direct callers'.
- **Each step spent far more time than CPU.** tests/integration used 120 CPU s in 448 s and zone 113 CPU s in 356 s,
  with load 47 to 69 on 18 CPUs. The same tree's first attempt (fake team without v55, fixed in 2e66a1af) ran
  tests/integration in 391 s at load 57. The machine's other work may account for some of the gap between CPU and
  elapsed time, but these figures cannot separate it from waits or I/O inside the tests themselves (Nagatha,
  slow-9-report#1).

## What follows
- **No rule change.** Rule 11 already says what each step runs; R-42's RIT selector (`[land] rit_selector`, after
  cli's v55-run-sh-rit-selector lands) is the planned cut for the tests/integration step.
- Production merges reach all three zones by nature, so they will stay near the limit until the selector is on.
- This report closes slow#9 (`land slow-9-report --fixes slow#9`).
