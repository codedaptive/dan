# Decisions and sweep log, 2026-10-26 (continues decisions-2026-10-25.md)

## Poke 01:39: sweep round-1 results for Sol max, Sonnet low; switched at 01:40

Commands: `bash run-poke.sh` (spend, erawatch, sweep, idlecache, waitprobe, ctxtypes, reqtree), then `python3 -I sweep.py --apply`.

| Seat | Pair | n | Stop rate [95% CI] | $/run | Minutes | Compared with |
|---|---|---|---|---|---|---|
| request-lead | **sol-6.1-max** | 30 | **37%** [22–55%] | $0.48 | 38.7 | sol-high 54%, sol-xhigh 57%, sol-medium 71%, opus-medium 18% ($1.87) |
| preflight-checker | **sol-6.1-max** | 30 | **17%** [7–34%] | $0.35 | 5.3 | sol-high 29%, sol-medium 25%, opus-medium 11% ($1.54) |
| test-runner | sonnet-5.5-low | 26 | | $0.141 | 1.3 | haiku-low $0.006 (0.8m), haiku-xhigh $0.020 |
| port-mapper | sonnet-5.5-low | 33 | | $0.211 | 1.1 | haiku-medium $0.060 (3.4m), haiku-max $0.647 (15.5m) |

**Requests** (`reqtree.py`, CTX1). Sol max is the best Sol lead so far, and close to Opus per delivered task. Caveats: the samples are small, and CTX1 tasks are still being retried.

| Lead | Requests | Complete | $/complete | Tasks | Attempts/task | Delivered | $/delivered |
|---|---|---|---|---|---|---|---|
| **sol-max** | 31 | **65%** | **$3.57** | 25 | 1.8 | 72% | $6.01 |
| sol-high | 82 | 46% | $8.25 | | | 68% | $7.69 |
| opus-medium (pro-only) | | 79% | $4.62 | | | 88% | $5.67 |

**Switched at 01:40:**

| Seat | From | To |
|---|---|---|
| R1 request-lead | sol-max | sonnet-5.5-high |
| R2 preflight-checker | sol-max | sonnet-5.5-high |
| R3 test-runner | sonnet-low | sonnet-5.5-medium |
| R4 port-mapper | sonnet-low | sonnet-5.5-medium |

**Fix, slices.csv windows (01:50).** Two bugs mislabelled runs in `calibration.csv` and `reqtree.csv`. `window_of` took the first matching row, so the open CTX1 era row labelled every run after 16:09 as "CTX1". The per-role sweep rows also overlapped across seats. Changes:

- **calibrate.window_of(t, seat):** the seat's own sweep row first, then general windows. It never returns an ERA row.
- **calibrate.era_of(t, team):** ERA rows set the era, for moot only.
- **sweep.py:** closes the role's open row when it switches.
- **slices.csv:** closed the four 22:14 rows at 01:40.

Window labels in calibration.csv before this fix are unreliable after 16:09 on 10-25. The model and effort columns were always right.

Hot-reload lag shows up in the corrected windows: 22 Haiku-max mapper runs and 12 Sol-high preflight runs started after the 22:14 switch. sweep.py counts by pair, so its sample counts are unaffected.

## Timed poke 04:00, poke 07:58, and the 10-26 stall

**04:00 (poke-at.sh).** `poke-0400.out`, `apply-0400.out`; commit `1e2f4d8`.

| Seat | Pair at 04:00 | n | Stop rate [95% CI] | $/run | Minutes | Switched to |
|---|---|---|---|---|---|---|
| request-lead | sonnet-5.5-high | 18 | 28% [12–51%] | $0.69 | 22.3 | sonnet-5.5-xhigh |
| preflight-checker | sonnet-5.5-high | 12 | 0% [0–24%] | $0.85 | 4.9 | sonnet-5.5-xhigh |
| test-runner | sonnet-5.5-medium | 36 | | $0.18 | 1.3 | opus-5.5-low |
| port-mapper | sonnet-5.5-medium | 18 | | $0.25 | 1.9 | opus-5.5-low |

**The stall.** Bob's 07:53 note: a Claude Code auto-mode classifier billing notice was open in 9 lane tabs and held their Bash and MCP calls (`stallprobe.py`, `hangprobe.py`; team general.log).

- **It started at 04:34, not 05:35.** Across moot, calls per 5 minutes fell from 315 (04:30) to 38, then 12, then about 0.
  - 12 subagent runs in those lanes made their last call between 04:34 and 04:43 and never handed back. That includes leads in CorpusKit, GeniusLocusKit, PersistenceKit and mootx01, plus their coders, preflight and reviewers.
  - ModelRuntimeKit went silent at 04:34, while it held the tested push slot granted at 04:33. LocusKit went silent at 04:40.
- **The push hold made it worse.** Orc held every exchange push behind ModelRuntimeKit's slot. It reassigned the slot at 05:34 ("silent since 04:30… my 05:13 deadline passed unseen") and lifted the hold at 06:01.
  - Patrol had already flagged DEAD LEADs at 05:03.
- **It cleared at 07:51–07:53,** when the notice was acknowledged.
- **Logged as INCIDENT row `STALL-1026`** (04:34–07:53) in slices.csv. Runs that overlap it are now left out of the stop rates, cost and time used by calibrate.py, sweep.py (counted samples) and reqtree.py (summaries; the csv keeps them with `incident=1`). 2 requests ($6.34) are flagged.
- **Effect on the sweep:** the 04:02 pairs lost about 3.3 h. At 08:02:

  | Seat | Pair | Samples |
  |---|---|---|
  | request-lead | sonnet-xhigh | 0 |
  | preflight-checker | sonnet-xhigh | 1 |
  | test-runner | opus-low | 8, after dropping 2 that overlapped the stall |
  | port-mapper | opus-low | 2 |

  No switch at 08:02.

**Request level, lead pairs** (`reqtree.py`; the stall is excluded):

| Lead | Requests | Complete | $/complete | Median wall time | Tasks | Delivered | $/delivered |
|---|---|---|---|---|---|---|---|
| sonnet-high | 26 | 77% | $3.84 | **23m** | 24 | 75% | $6.41 |
| sol-max | 32 | 66% | $3.69 | 37m | 21 | **86%** | **$4.95** |
| sol-high | 82 | 46% | $8.25 | | 52 | 69% | $7.37 |
| opus-medium (pro-only) | 56 | 79% | $4.62 | 41m | 49 | 88% | $5.67 |

## Leads judged by what landed, not by what they said (08:15)

Bob asked whether leads were measured on what they did or on what their team got done. Until now the answer was a mix:

- **The sweep's stop rate** came from the lead's own report (its STATUS line), and its cost and time covered the lead's run only.
- **reqtree's $** covered the whole team tree, but "complete" was still the lead's own claim.

`delivered.py` now takes ground truth from the team's general.log: did the lane push that task's feature to exchange? A rework suffix (-2, -3) is ignored when matching. The stall is excluded. The poke now runs it.

| Lead (last attempt) | Tasks | Lead said complete | **Pushed to exchange** | Said complete, not pushed | Team $ per pushed task |
|---|---|---|---|---|---|
| sol-max (CTX1) | 21 | 86% | **71%** | 3 | **$5.94** |
| opus-medium (pro-only) | 49 | 88% | **69%** | 10 | $6.35 |
| sonnet-high (CTX1) | 24 | 75% | 46% | 7 | $10.49 |
| sol-high (CTX1) | 52 | 69% | 40% | 18 | $12.63 |
| sol-xhigh (pro-only) | 17 | 53% | 71% | 3 | $4.78 |
| sol-medium (pro-only) | 14 | 64% | 64% | 2 | $5.36 |

- **The leads' own claims overstate delivery by 15–30 points,** except sol-xhigh and sol-medium.
- **On landed work, Sol max matches Opus medium at a slightly lower team cost.**
- **Caveat:** Sonnet high's tasks finished between 01:40 and 04:02, just before the stall and the push hold (04:33–06:01, lanes wedged until 07:53). Some of its 7 "said complete, not pushed" tasks may still land, so recheck it.
- **Next level, not yet measured:** whether pushed work was later promoted to develop (Nagatha) without being reverted.

## What landed, by every seat (10:10)

Commands: `bash run-poke.sh`, then `python3 -I delivered.py` → delivered.out. The scope is tasks (lane + task, all attempts) in the pro-only and CTX1 eras, with the stall excluded.

**Integration can't be measured yet.** Nagatha's only integration push since 10-24 was at 08:20, and it was the frozen R-291 set: features pushed between 10-14 and 10-23. So for the sweep period, "landed" means pushed to exchange.

**Leads, adjusted for lane mix** (observed pushed against expected from each task's lane rate):

| Lead | Tasks | Pushed | Observed/expected | Team $ per pushed task |
|---|---|---|---|---|
| sol-xhigh (pro-only) | 17 | 71% | 1.34 | $4.78 |
| sol-max (CTX1) | 21 | 71% | 1.09 | $5.94 |
| sol-medium (pro-only) | 14 | 64% | 1.08 | $5.36 |
| opus-medium (pro-only) | 49 | 69% | 1.05 | $6.35 |
| sonnet-high (CTX1) | 23 | 52% | 0.93 | $7.70 |
| **sol-high (CTX1)** | **52** | **40%** | **0.73** | **$12.63** |

Sol high is the one clear loser. The rest are near par, within noise at these sample sizes.

**Other seats, adjusted for the lead they worked under:**

| Seat | Observed/expected by pair |
|---|---|
| preflight-checker | sol-high 1.27, sol-medium 1.16, sol-xhigh 1.11, sol-max 1.10, sonnet-high 1.10 |
| port-mapper | haiku-max 1.25, haiku-medium 1.19, sonnet-low 0.96, sonnet-medium 0.96 |
| test-runner | sonnet-medium 1.20 (n=8), haiku-low 1.13, haiku-xhigh 1.07, sonnet-low 0.96 |

- **Raw numbers misled here.** Unadjusted, haiku-xhigh runner looked like $24 per pushed task and sol-high preflight like 61% pushed. Both were their lead's effect, not their own.
- **Model choice in these seats shows no clear effect on landed work.** Pick them on cost and time:
  - **test-runner:** haiku-low at $0.006 and 0.8 min.
  - **port-mapper:** haiku-medium at $0.06 and 3.4 min.
  - **preflight-checker:** sol-medium ($0.36, 6.0 min) or sol-max ($0.35, 5.3 min).
- **The lead is the seat that decides delivery.**

**Caveats:**
- The samples are small: 4–59 tasks per pair.
- The leads compared span two eras: pro-only, with compaction and the 5-minute cache, against CTX1.
- The adjustment is one-way only: lane for leads, lead for the other seats.

**Sweep 10:10** (commit `498286d`). Each pair below reached 10 samples and was switched to sol-6.1-low.

| Seat | Pair tested | n | Stop rate [95% CI] | $/run | Minutes |
|---|---|---|---|---|---|
| request-lead | sonnet-5.5-xhigh | 10 | 20% [6–51%] | $1.18 | 34.9 |
| preflight-checker | sonnet-5.5-xhigh | 10 | 0% [0–28%] | $0.90 | 7.1 |
| test-runner | opus-5.5-low | 34 | | $0.30 | 0.9 |
| port-mapper | opus-5.5-low | 14 | | $0.26 | 1.1 |

## 2026-10-27 23:30: v2 first read, and the preflight watch (Bob agreed)

**Spend, v2 (20:34–23:15, 2.7 h) against v1 CTX1 (10-25 16:12–23:13):**

| | v1 | v2 |
|---|---|---|
| Whole team | $93/h | $46/h |
| Long-running sessions | $40/h | $15/h |
| Subagents | $53/h | $31/h |
| Watcher calls | 26% of calls | 0 |
| Call volume | about 3,300/h | about 1,460/h |

Part of the drop is less work: call volume fell by more than half.

**Requests** (`reqtree.py` + `v2req.py`):

| | v1 (98 requests) | v2 (14 requests) |
|---|---|---|
| Pushed | 53% | 36% |
| $ per pushed task | $6.63 | $10.91 |
| Median wall time | 41 min | 29 min |
| Coder runs blocked | 38% | 68% |
| Reviewer FAIL or RESCOPE, per request | 0.17 | 0.57 |
| Preflight RED | 26 of 98 | 1 of 14 |

**The watch:** preflight on Haiku xhigh (untested) almost stopped issuing REDs while later stops rose.
- **Decision (Bob):** no change for about 10 more requests.
- **Trigger:** if preflight stays near zero REDs and coder blocks and reviewer stops stay high, move preflight back to Sol. The proven RED rate there is 16–25%. That is a one-role change.
