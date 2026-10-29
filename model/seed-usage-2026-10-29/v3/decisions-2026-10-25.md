# Roster v3: decisions, assumptions and how each will be checked (2026-10-25)

**Who decided what.** Bob's sheet (models.xlsx) improved the picks on disk. Claude's review (roster-v3-review-2026-10-25.md) then improved Bob's sheet. Every pick below rests on assumptions, and each assumption has a test so the data can confirm or refute it.

**Start of the measured period.** 2026-10-25 02:30 local. That is when Codex Plus was turned off; from then on, all Codex traffic runs on Pro. The period's baselines are the runs from 10-24 00:18 to 10-25 02:30 (period F), unless a row says otherwise.

**How to re-run the checks.** Run these from the analysis folder; all of them only read files.

```
CUTOFF=2026-10-25T02:30 python3 -I spend.py
python3 -I agg.py
CUTOFF=2026-10-25T02:30 python3 -I tokrate.py   # skill-free metrics per role x model: tokens, minutes, sec/call, $
python3 -I rolecostF.py                         # $/run, minutes, commit share, verdicts per role x model
python3 -I codexperf.py                         # cache behaviour per role x model
python3 -I probe6.py                            # request-lead relaunches
```

**Scoring sources.**
- Skill: AA Intelligence Index (II) and Terminal-Bench 4.0 (TB), downloaded 10-25.
- Planning cost and time: models.csv, AA per-task figures.
- Validation: our own measured runs.

## Rules everyone agreed

| ID | Rule | Why |
|---|---|---|
| R1 | Each role has a primary and a fallback; one is Claude and one is Codex | The fallback serves when the primary's quota pool runs out. That can last hours or days, so the fallback must come from the other pool |
| R2 | The primary is the best price, performance and time of either pool that clears the role's floor | The goal is to get the most work done per dollar of plan fees without losing quality |
| R3 | The fallback must clear the floor too, and is chosen by the same test | It may carry the role's full load for a long time |
| R4 | Coder tries escalate: each try must be clearly stronger than the one before | Escalation happens after a failure, and is separate from quota fallback |
| R5 | No Opus except where Bob placed it, and then only at medium | Opus is too expensive |
| R6 | Excluded models: sol-6.1-max (Bob: a poor coder in his tests); sonnet-5.5-medium and sol-6.1-low from coding; Astra (5× Sol's price per token for the same score); Luna wherever terminal work is needed (TB 0–13) | Bob's tests, AA's scores, and our measured Astra runs |

| R7 | **Effort extremes come last.** In a non-coding role (lead, pre-flight, coordinator, reviewer, staff), try `max` or `low` only after `xhigh` or `medium` has been tested in that same role. sol-6.1-max is allowed in non-coding roles that need thinking; it stays excluded from coding (R6) | Bob, 10-25. Max is slow and Bob's tests found it a poor coder. Each step out should be measured against the level next to it |
| R8 | **Seats that gate other work need a judgment floor:** GDPval ≥ 1540 (Sonnet high level) as well as the index floor. These seats are lead, pre-flight, coordinator and reviewer | bench-retro-2026-10-25.md: Sol medium (GDPval 1450, Briefcase 1359) failed exactly these seats, though it matched the Claude models on the index, terminal work and tools |

| R9 | **Candidates for non-coding seats:** sol-6.1-low and sonnet-5.5-medium, which stay excluded from coding (R6). In non-coding doer seats, **sol-6.1-low and Luna can duel Haiku** | Bob, 10-25. Low effort is cheap and fast. The doer seats (port-mapper, test-runner, comment-reviewer) are short, scorable jobs where a cheaper model may be enough |

## Bob's effort model (Claude), as hypotheses the sweep can test

| ID | Effort | Bob's description | Measurable signal |
|---|---|---|---|
| H-low | low | "Let's chat about this." Can be led to a conclusion, then acts only within its scope | Short runs, few calls. Stops when the work leaves the stated scope |
| H-medium | medium | "Let's brainstorm." Explores options, tries several things, asks preference questions | Higher share of reports ending on a question or asking for a ruling. More options weighed per report |
| H-high | high | "Go get this done." Handles 1–3 hours of work | Runs of up to 1–3 h finish. Low share of runs ending on a question |
| H-xhigh | xhigh | "See you tomorrow, do good work." Does everything possible to keep working, unless the choice is high-risk | Lowest stop rate, except stops on real risk. Longest runs |
| H-max | max | Makes decisions and keeps going; thinks much longer the more dangerous the risk–reward | Lowest stop rate. Output per call grows on risky steps. Watch the downstream FAIL rate, which is the cost of deciding alone |

`effort-curve.txt` now reports, per seat, model and effort:
- the stop rate;
- **asks**: the share of reports ending on a question or asking for a ruling or decision;
- **out/call**: output tokens per call, including thinking;
- **≥60m**: the share of runs an hour or longer;
- $ per run and minutes per run.

**What the data says so far (request lead, Pro only and mixed-plan):**
- **Opus medium** asks in 24–33% of reports and stops 18–22% of the time, with 20–47% of runs an hour or longer. That fits H-medium (it asks), though it does long work.
- **This seat is an "H-high" job,** in Bob's terms: one request taking about 1 hour, run end to end. Yet it runs at medium. **Prediction:** a Claude lead at high stops and asks less.
  - Sonnet high (S4) tests this cheaply.
  - Opus high is the costly check, if Sonnet high is not enough.
- **Sol medium stops 71% of the time but asks in only 15% of reports.** It stops by declaring itself blocked, not by asking a preference question.
  - So Sol's stops are rule-literal halts, not H-medium brainstorming.
  - Whether Bob's effort model holds for Codex models is one of the things the sweep measures. If it doesn't, each vendor needs its own effort map.

## Assumptions behind every pick

| ID | Assumption | Why we believe it | How it will be checked | What would refute it |
|---|---|---|---|---|
| A1 | Codex caches as well as Claude inside Claude Code | Since 10-24 00:18, later calls in a run were 93–98% cached for Sol, Astra and Luna (codexperf.py) | Cached share of later calls per Codex role, after the cutoff | Below 90% in any Codex primary |
| A2 | Plus was the cause of much of Sol's slowness; Pro is faster | Bob: Plus has a 5-hour usage window and lower priority. On 10-24, under mixed plans, Sol xhigh as port-coder took 29.6 s per call | Port-coder Sol xhigh seconds per call after the cutoff | Still above about 22 s per call (Opus xhigh in the same role: 15.7 s) |
| A3 | AA's skill rankings carry over to our tasks | AA tested models in Claude Code and Codex on real repositories | Each role's quality measures (see the rows) for the new primary against the baseline | A new primary is worse on quality despite a higher AA score |
| A4 | models.csv's cost ratios hold roughly in our setup; its minutes may not | Measured: Sol port-coder costs 0.37× Opus xhigh per run, while models.csv predicts about 0.11×. Sol was slower than models.csv's minutes suggest | Measured $ per run and minutes per run, against models.csv | Recorded, not pass or fail: the calibration is updated from what we measure |
| A5 | The Pro account can carry Codex as primary for about 70% of today's spend | On 10-22 the Pro 200 account was at 20% of its weekly limit | Pro weekly usage, from the proxy dashboard (Bob) | Above 80% of its weekly limit, or Sol runs waiting or failing on quota |
| A6 | The effort that is launched is the effort that runs | Checked 10-25 (effortprobe2–4.py). Effort changed in exactly two ways, and in no other. **(a)** The `/effort` command typed into a session: 49 times since 10-19, including batches across staff sessions on 10-19 16:08–16:12 and 10-20 22:06–22:07, and Orc-Moot on 10-24 06:30. It changes that session from then on and saves the level as the default for new sessions. Without it, sessions run at their launch effort (Kong's latest session: 3,175 of 3,175 turns at its launch effort, high). **(b)** A parent putting `effort` (and sometimes `model`) in its Agent call, which overrides the agent file. Sol coders did this in 212 of 767 runner starts, choosing `effort: max`. Every other subagent family ran at its file's effort (opus 2,230 of 2,231, sol 979 of 982, astra and luna all) | Effort recorded on each turn, against the roster; `/effort` commands and Agent calls carrying `effort` or `model`, counted after the cutoff | Any turn at an effort the roster doesn't set, unless a logged `/effort` or Agent override explains it |
| A6a | **The effort of Orc-Moot and the Designer is Bob's dial, not a roster setting** (Bob, 10-25) | Bob sets it with `/effort` to match the work: **low** while talking, **medium** while brainstorming, **high** for 3–4 hour efforts, **xhigh** overnight. The launch effort is only the starting point | K1 and K2 are measured **per effort level**, using the effort recorded on each turn; $ per hour is not compared across levels. The `/effort` commands give the timeline of Bob's modes | Not refutable: this is a policy. A level that stays on with no matching activity is worth a note to Bob |
| A6b | A parent never sets the effort or model of a subagent; the agent file does | An Agent-call override was the only cause of subagent effort drift (Sol coders, `effort: max` on test-runner) | agent-effort-guard.log (refusals), and per-turn effort of subagents against their agent file | Any subagent turn at an effort other than its file's |
| A8 | Agent files and launch strings name the **alias** as the model, for example `model: Coordinator`. The proxy turns the alias into the primary or the fallback, and does account round-robin by affinity. So quota fallback happens without regenerating any agent | Bob, 10-25 | Each transcript line carries `requestedModel` (the alias) and `message.model` (the model actually served). Count the share of each alias's calls served by its fallback, and how long each fallback lasts | requestedModel missing, or the served model not recorded. Fallback calls would then be priced and attributed wrongly |
| A9 | Affinity keeps a session on one account, so its cache stays warm across calls | Bob: the affinity-based round robin | Cached share of later calls per alias. Also check whether a session's calls ever switch account (the served model staying the same doesn't prove this) | Cached share below 90% for any alias |
| A7 | Once Codex carries most of the load, 6 of the 8 Claude accounts are enough | Claude's share of the load falls by about 60%, and dropping 2 accounts removes 25% of capacity | Claude weekly usage across the accounts, against today's | Above 65% of today's usage |

## Role by role

The baseline is what ran on 10-24 F. Bob's sheet's own picks were never run, so they have no baseline.

| ID | Role | v3 primary / fallback | Why | Baseline (10-24 F) | Test | Pass if |
|---|---|---|---|---|---|---|
| D1 | zone-coordinator | sol-6.1-medium / sonnet-5.5-high | Sol medium is at least as strong as Sonnet high (II 48 vs 47, TB 48 vs 44) at about a quarter of the per-task cost (models.csv). It mostly waits, so speed matters less | Sonnet high: $1.22 a run, 156 min, 44 calls; 62% of its cost is cold-cache rebuilds | $ per run; how often its leads are relaunched (a proxy for brief quality); minutes from request to push | $ per run ≤ 60% of baseline, no rise in relaunch rate |
| D2 | request-lead | sol-6.1-medium / sonnet-5.5-high | Bob's sheet chose a cheaper lead than Opus. Sol medium beats Sonnet high on II, TB, cost and time. **Risk: II 48 is below the previous Opus medium (51).** Failed leads drive the relaunches | Opus medium: $1.64 a run, 52 min, 34% commit by the lead; 436 relaunches across 380 requests (all periods) | $ per run; relaunches per request; reviewer PASS rate on its requests | $ per run ≤ $0.80, relaunches per request no higher, PASS rate no lower |
| D3 | preflight-checker | sol-6.1-medium / sonnet-5.5-high | Bob's picks (Haiku xhigh 41, Sol low 42) were below Floor 43. Haiku max is too slow (7 min per task; 129+ min a run as port-mapper). Sol medium is 48, strong on long documents, cheap. **Risk: time. Sol xhigh took 15.5 min a run against Opus medium's 4.6, under mixed plans** | Opus medium: $1.53 a run, 5.1 min, 8.8 s per call | minutes per run; $ per run; whether the lead accepts the report (no second pre-flight on the same request); share of AMBER and RED verdicts | ≤ 7.7 min a run (1.5× baseline), ≤ $0.75 a run, re-run rate and verdict mix no worse |
| D4 | port-coder 1st try | sol-6.1-medium / sonnet-5.5-high | Sonnet medium is excluded (R6). Sol medium (48) clears Floor 46 and is cheaper than Sonnet high. Sonnet high (47) is the Claude fallback | Sol xhigh as 1st try: $0.55 a run, 12.1 min | $ per run; share of units that reach try 2 | $ per run < $0.55, with no more than +10 points of units reaching try 2 |
| D5 | port-coder 2nd try | sol-6.1-xhigh / opus-5.5-medium | Unchanged. Measured on 319 runs | Sol xhigh: $0.55 a run, 12.1 min | $ per run, minutes, share reaching try 3 | Stays near baseline |
| D6 | port-coder 3rd try | opus-5.5-medium / sol-6.1-xhigh | Replaces opus-high / Astra (R5, R6). The step up comes from the Claude primary. With Sol max excluded there is no stronger Codex coder | Opus xhigh as last try: $1.48 a run | Share of units that still fail at try 3 | Recorded. If it is high, reconsider Opus high at try 3 |
| D7 | mechanical-coder 2nd try | sol-6.1-high / sonnet-5.5-high | Sonnet medium is excluded. Sol high (50) is a real step up from try 1's fallback, Sol medium (48), and is cheaper and faster than Sonnet high | none in F. Sol high's pre-fix cost of $3.30 a run is not valid | $ per run, share reaching try 3 | $ per run < Sonnet high's $0.88 |
| D8 | test-runner | haiku-5.5-low / sol-6.1-low; Floor 30 → 29 | Haiku low scores 29 and has run well (1,210 runs, 1.2 min, $0.01). Luna can't do terminal work, so Sol low (TB 31) is the fallback | Haiku low: 1.2 min, $0.01 | protocol errors (a report not in the fixed shape, or a second run of the same tree) | No rise |
| D9 | comment-reviewer duel | haiku-5.5-xhigh vs sol-6.1-low | R1: the old duel was two Claude models | Haiku xhigh: $0.12, 12.5 min | Judge's choice between the two | Recorded |
| D10 | Codex plan | Plus off, Pro only | A2, A5 | see A2 | see A2, A5 | see A2, A5 |

## Results and changes

**D2 result (10-25 07:00): failed. The request lead is switched back to opus-5.5-medium, with sol-6.1-medium as fallback (roster v3b).**

- **Evidence** (v3-review-1-2026-10-25.md):
  - Sol-medium leads completed 10 of 34 runs (29%); Opus medium completed 154 of 191 (81%).
  - Leaving out the 6 missing-graph blocks, Sol leads still blocked 18 of 28 (64%), against 19% for Opus.
  - moot pushed about 3 units an hour, against 18–24 on 10-24.
- **Why switch now instead of waiting for more data.** The queue (leftover, disputed requests) is the main confounder. Running the same queue with a different lead is the fair comparison. The lead's own cost is small, about $0.20 against $1.64 a run, while its outcome decides all the work downstream.
- **Kept on purpose.** Pre-flight stays on Sol medium, so its RED rate can be read on its own: 29% under v3, against Opus's 11%. The lead may not overrule a RED.
  - **Next decision:** after about 20 pre-flights under the Opus lead, if RED is still above about 20%, move pre-flight to a Claude primary.
- **Team-moot restarted 10-25 07:02.** Only team-moot's agents were reinstalled. team-aimodel still has the v3 request-lead file, which its lab lanes (bilby-lab) don't use.

**Round 1 (v3c), installed 10-25 11:53 in team-moot.** The request lead and pre-flight are on sol-6.1-xhigh, each with opus-5.5-medium as fallback. The coordinator is unchanged (Sol medium) until round 2.

- **Prediction** (bench-retro): Sol xhigh's GDPval is 1539, about Sonnet high's 1548, though its Briefcase score is still 133 lower. So xhigh may hold these seats where medium failed.
- **Pass lines, after about 3 hours or about 30 leads:**

| ID | Seat | Measure | Pass line | Baselines |
|---|---|---|---|---|
| D2b | Lead | Blocks the lead causes itself: not counting pre-flight RED or reviewer FAIL, which it may not overrule | ≤ 12% | Opus medium 4 of 43 (9%) |
| D2b | Lead | Share of leads that complete | ≥ 65% | Opus medium 72% |
| D2b | Lead | $ per run | ≤ $0.80 | Opus medium $1.35 |
| D3b | Pre-flight | RED rate | ≤ 15% | Opus 11%, Sol medium 26–29% |
| D3b | Pre-flight | Time per run | ≤ 7.7 min | |

- **What happens next (R7):**
  - **If xhigh passes**, try sol-6.1-high in the same seat to save more.
  - **If xhigh fails close to the line**, sol-6.1-max may be tried. These are non-coding seats, so R7 allows it.
  - **If xhigh fails clearly**, the seat goes to a Claude primary.

**Effort sweep (Bob, 10-25 12:16). This replaces D3c's revert.**

**The aim** is the rate of improvement per effort step for each model in each seat. So over-test, change one step at a time, and collect a lot of data even when a step is only a little better. Grok follows as the third-leg spot check, once the GPT and Claude curves are extensive.

**How each slice is set up:**
- Both the request lead and pre-flight change together. Their stop metrics can be read apart: pre-flight RED, and the blocks the lead causes itself.
- Each slice runs until it has at least 40 handback reports per seat. About 100 are needed to separate a "little better" step, so slices repeat if a difference is small.
- Slice windows are logged in `slices.csv`. `calibrate.py` tags every run with its window, and writes `effort-curve.txt`: the stop rate with 95% CI, $ per run and minutes per run, at each effort.

| Slice | Request lead | Pre-flight | Why |
|---|---|---|---|
| S1 (from 12:16) | sol-6.1-xhigh | sol-6.1-xhigh | Medium is measured on Pro (lead 71% stop, pre-flight 25% RED). Pre-flight xhigh is so far measured only in the cache-broken era (44% RED) |
| S2 | sol-6.1-high | sol-6.1-high | Fills in the medium → xhigh curve |
| S3 | sol-6.1-max | sol-6.1-max | R7 allows max in non-coding seats once xhigh is tested |
| S4 | sonnet-5.5-high | sonnet-5.5-high | The Claude curve: Bob's original pick. Opus medium already has a baseline |
| S5 (optional) | sonnet-5.5-xhigh | sonnet-5.5-xhigh | The next Claude step |

**Low end of the curve (R9).** R7 allows these: medium is already measured in both seats.

| Slice | Request lead | Pre-flight |
|---|---|---|
| S6 | sol-6.1-low | sol-6.1-low |
| S7 | sonnet-5.5-medium | sonnet-5.5-medium |

**Doer duels (R9):** Haiku against Sol low, and Haiku against Luna.

| Seat | Duel method | Why this method | How it is scored |
|---|---|---|---|
| port-mapper | **Shadow duel**: pre-flight starts the challenger on the same prompt, but only Haiku's map is used | Keeps pre-flight's RED rate clean | Each map's recall and precision against the files the change actually touched (the 10-21 bake-off method), plus $ and minutes |
| test-runner | **Time-sliced**, not shadow | A shadow runner would run every build and test twice and load the machine | Protocol errors (a report not in the fixed shape, or a second run of the same tree), plus minutes and $ |
| comment-reviewer | It already duels Haiku xhigh against Sol low | | The zone coordinator judges |

**Context windows (Bob, 10-25 15:00).**

*Who owns what (superseded 10-25 15:20):*
- **This chat now owns both the plumbing and the analysis on v1** (Bob, 10-25 15:20). v2 no longer needs to do it.
- *Earlier the same day:* the v2 agent owned the mechanics (putting back Claude Code's default auto-compact windows and setting the cache TTL per role), and this chat owned the spend and effectiveness side.

*State of the v1 plumbing at 15:20 (uncommitted; deployed only by a relaunch):*

- **Default compaction.** Already done in the files by the v2 agent:
  - the team .tomls no longer set `compact_window` or `orc_compact_window`;
  - `bin/codeteam` passes no `autoCompactWindow` when none is set;
  - `CODETEAM_CTX_WINDOW` (the zone guard's 70% handoff prompt) now uses `default_ctx_window(model)`: 1M for Claude models, 200k for `gpt-*`.
- **Cache TTL.** Added by this chat. `bin/codeteam` writes `"promptCacheTtl": "1h"` into every codeteam-launched session's settings. A manifest's `session_cache_ttl` overrides it.
  - That covers the orchestrator, designer, staff and zone coordinators. Subagents keep Claude Code's automatic 5 minutes.
  - Verified in Claude Code 2.1.307: `promptCacheTtl` is the main-conversation TTL ("5m"/"1h"), and `subagentPromptCacheTtl` or an agent's `experimental.cacheTtl` is per subagent.
  - Backup: `bin/codeteam.bak-2026-10-25-ctx`.
- **Idle compaction.** Left at Claude Code's default, which is on (Bob had already answered this).
- **The gpt window.** Added by this chat. A manifest's `gpt_context_tokens` exports `CLAUDE_CODE_MAX_CONTEXT_TOKENS` for `gpt-*` sessions and uses the same figure for `CODETEAM_CTX_WINDOW`. It is not yet set in any manifest; **the value is Bob's call.**
  - Today Claude Code assumes 200k for `gpt-6.1-sol(...)`. That also caps every subagent of a Sol lane, which is why moot's subagents compact at about 165k.
- Bob's position: "aggressive small context across the board" made models act dumber, and Opus was then pushed in to compensate.

*Evidence so far* (`ctxprobe.py`, team-moot subagent runs since 10-24 00:18):
- **Where subagents compact:** at about 165k tokens. That is about 83% of the moot lanes' 200k window, which subagents inherit.
- **Compacted runs against runs that didn't compact:**

| Seat (model) | Stop rate, compacted | Stop rate, not compacted | Cost | Time |
|---|---|---|---|---|
| test-writer (Haiku) | 82% [72–89] | 61% [51–70] | ×3 | ×3.4 |
| pre-flight (Opus) | 25% RED [10–50] | 10% [7–15] | ×2 | |
| port-coder (Sol) | 75% | 70% | ×3 | |
| port-coder (Opus) | 80% | 67% | | |
| change-reviewer (Opus) | 8% | 13% | | |
| request-lead (Opus) | 14% | 19% | ×3.4 | 146 against 49 min |

- **How often subagents compact:** test-writer 45%, comment-reviewer 87%, Opus port-coder 33%, the rest 3–15%.
- **The caveat:** runs that compact are also the long, hard ones. So this is consistent with Bob's view, but it does not prove it.
- **Standing sessions:** zone coordinators had 74 manual compactions at a median 87k tokens (codeteam's early handoff) and 54 automatic ones at 168k. The Orc and Kong compact automatically at about 367k.

*Pricing fixed in the scripts on 10-25:*
- **Haiku 5.5:** the long-context rate starts above **100k** tokens. The scripts had assumed 200k, so Haiku runs over 100k were under-priced. agg.py and spend.py are fixed, and calibrate.py and sweep.py read the same rate through agg.price.
- **GPT-6.1 Sol:** above **272k** tokens, input costs ×2 and output ×1.5. Now modelled; no runs reach it yet.

*Deployed 10-25 16:07–16:12: team-moot restarted (era CTX1 in slices.csv).*

- **What changed:**
  - **Sol's window:** `gpt_context_tokens = 1000000` in moot.toml. Bob: Sol is far cheaper than Claude, so let it use its full window. Its price step above 272k only matters for subagents, which are short-lived unless they block.
  - **Compaction:** Claude Code's default.
  - **Cache:** `promptCacheTtl` 1h for every codeteam session.
- **Checked in the launch scripts:**
  - lanes: `CLAUDE_CODE_MAX_CONTEXT_TOKENS='1000000'`, `CODETEAM_CTX_WINDOW='1000000'`, `"promptCacheTtl": "1h"`, and no `autoCompactWindow`;
  - Kong: 1M and 1h;
  - Nagatha (Sol): 1M, with the max-context env set.
- **The sweep continues across the boundary,** but comparisons must stay within one era.

*Cache survival across idle gaps* (`idlecache.py`, moot standing sessions, 10-24 00:18 to 10-25 14:39 (scan time of calls.pkl then), before 1h was deployed):

| Model | Cached share, gap under 5 min | Cached share, gap 5 min or more | Lost per cold wake | Total lost in that window |
|---|---|---|---|---|
| Sonnet | 95–99% | 6–13% | about $0.24 | $116 |
| Opus | 95–99% | 1–12% | about $0.85 | $184 |
| Sol | 99% | **96–97% at 5–60 min, 91% past 60 min** | | about $2 |

- **The Claude cache died at 5 minutes;** the 1h TTL is the fix. **The Codex cache survived idle gaps.** So the Codex "cache problem" is not current: this proxy path caches Sol well, idle or not.
- **The proxy code** (CLIProxyAPI upstream, cloned read-only to /tmp/research, HEAD 3078035, 10-25):
  - For Claude Code traffic to Codex models, it derives a stable `prompt_cache_key` and `Session-Id` from the Claude Code session id plus the agent id. That gives one cache per session or subagent.
  - It deletes `prompt_cache_retention` and `prompt_cache_options` on the Codex route.

*Subagents that sit waiting* (`waitprobe.py`, gaps of 5+ min between a run's own calls):

| Seat (model) | Runs that waited | Waits | Total waiting | Longest | Cached after a wait | Lost |
|---|---|---|---|---|---|---|
| request-lead (Opus) | 284 of 303 (94%) | 1,789 | **276 h** | 4.1 h | 97% (leads write 1h cache) | $133 |
| change-reviewer (Opus) | 26% | | 13.5 h | | 5% | $35 |
| port-coder (Sol) | 14% | | 33.8 h | | 100% | |

- **The cost of waiting is now small; the cost is time.** Leads sit on their workers for hours, and that holds requests open.
- Bob's direction: design the long waits out of the system.

*Era boundary:* when the v2 agent's window and cache changes reach team-moot, that time starts a new era in `slices.csv`. Sweep comparisons stay within one era, and the effect of the window change gets measured: compaction rates, stop rates, cost and time, before against after.

**Sweep procedure (Bob, 10-25 12:55).** When Bob pokes, Claude does three things:
1. Runs `python3 -I spend.py && python3 -I sweep.py` in `~/devlop/codeteam/scratchpad/usage/v3/`.
2. Reads `sweep-status.txt`.
3. Runs `python3 -I sweep.py --apply` for every role whose current pair has reached its target.

**How the rounds work** (plan in `sweep-plan.json`, state in `sweep-state.json`):
- Each role (R1 lead, R2 pre-flight, R3 test-runner, R4 port-mapper) walks its pairs in rounds: every pair to 10 samples, then every pair to 30, then to 50. Roles advance independently.
- **A sample** is a run in that seat, served by that model and effort, with a handback report. It must start at least 5 minutes after a switch, and on the Pro plan only.
- **Baselines** count from 10-24 00:18.
- **What `--apply` does:** edits roster.md and routing.csv, rebuilds, checks routing, installs into team-moot, and logs the switch in `slices.csv`.

The R1–R4 pair lists are the S-, L- and R9 lists above, in one order.

**Later covariate** (Bob): lane preference. GLK's code is huge and QueueKit's is small. Each sample records its lane, and zone size (files and lines) will be joined in calibrate.py. Once the curves are filled in, that lets a model or effort be preferred per lane.

**Claude effort ladder in the doer seats (L-sweep), from 10-25 12:46.** Bob's aims:
- complete baseline data across the whole spread while the quota allows it, before quota is cut back;
- test whether the effort ladder holds across the Claude line-up;
- test the cost/time hypothesis in effort-cost-curve-2026-10-25.md: lower intelligence burns more per effort step, and max is a cost win only on small jobs.

| Step | test-runner (tiny job) | port-mapper (small job) | Already measured |
|---|---|---|---|
| L1 (from 12:46) | haiku-5.5-high | haiku-5.5-high | runner: low, medium, max. Mapper: medium, xhigh, max (5 runs) |
| L2 | haiku-5.5-xhigh | haiku-5.5-max (to 40+ runs) | |
| L3 | sonnet-5.5-low | sonnet-5.5-low | |
| L4 | sonnet-5.5-medium | sonnet-5.5-medium | |
| L5 | opus-5.5-low | opus-5.5-low | |

- **Size of each step:** at least 40 runs. The runner gets about 30 runs an hour and the mapper about 23, so each step takes about 2 hours.
- **What is scored:**
  - tokens, minutes and $ per run;
  - the runner's report-format errors;
  - the mapper's recall and precision, scored afterwards against the files each change touched.
- **The guard (A6b) matters here.** It stops parents raising the effort of these seats.

**Method (Bob, 10-25).** The test bed is real work as it arrives: changing, dissimilar workloads, not duplicate identical tasks. That is the difference from the AA benchmarks, which run identical tasks. It is deliberate: we are pressure-testing on real work. The variance it brings is handled four ways:
- large samples (40 or more per step, repeated when the difference is small);
- comparisons within one window, and within one era;
- a task-size proxy for each run: the size of the brief, and the files or tests named. With it, the cost curves can be read against task size;
- the 95% CI on every rate.

A step counts as "better" only when its range clears the previous step's.

**Afterwards:**
- the change-reviewer sweep (Sol high, Sol max, Opus medium and high are already measured);
- then the coordinator (needs a lane restart);
- then Grok in the seats it is predicted to suit.

**Era boundary to log:** Bob's new tmux and messaging system. It removes the polling and wake overhead, which changes the cost of the standing sessions and the time to hand work on. Its start time goes into `slices.csv` as a new era, so the curves are compared within one system version.

**D3c (10-25 12:11), superseded at 12:16 by the sweep:** pre-flight goes back to opus-5.5-medium, with sol-6.1-xhigh as fallback (roster v3d). Round 1 continues for the lead only.**

- **The calibration table settled it without waiting for round 1.** It is `calibration.csv`, built by `calibrate.py`.
- **Sol pre-flight RED rate:**
  - Sol medium: 25% (87 reports, Pro plan only).
  - Sol xhigh: 44% (125 reports, 10-19 to 10-23).
- **Opus medium pre-flight RED rate:** 18% (418 reports) and 11% (202 reports).
- **Why move it now:** a RED stops the lead, and the lead may not overrule it. Keeping Sol in pre-flight would also hide the result of round 1, since the lead's completion rate depends on pre-flight's verdict.

**Calibration findings so far (calibration.csv, 71 rows):**

1. **Codex models are stricter in gating seats, at every effort tested.** Across the seats that pass or stop other work, Codex models say no more often than Opus in the same seat, at the same Intelligence Index level:

| Seat | Codex model | Stop rate | Opus model | Stop rate |
|---|---|---|---|---|
| Pre-flight (RED) | Sol medium | 25% | Opus medium | 11–18% |
| Pre-flight (RED) | Sol xhigh | 44% | Opus medium | 11–18% |
| Change reviewer (FAIL) | Sol xhigh | 29% | Opus high | 12% |
| Change reviewer (FAIL) | Astra xhigh | 42% | Opus high | 12% |
| Request lead (blocked) | Sol medium | 71% | Opus medium | 18–23% (mixed and Pro eras) |
| Request lead (blocked) | Astra xhigh | 79% | Opus medium | 18–23% |

   - **No single benchmark separates these.** Astra xhigh clears the GDPval floor (1557) and still failed as lead. So R8 is necessary but not enough.
   - **The trait to measure for any new provider:** how often a model stops the line in a gating seat.
2. **The same seat on the same model varies a lot by era.** The Opus-medium lead completed 53% of the time in the cache-broken era (10-18 to 10-23), 82% in the mixed-plan era and 77% on Pro only. Compare models within the same era.
3. **The coder outcome column is unreliable.** The report text doesn't classify cleanly. Use $, tokens and minutes for coders until the coders return a fixed status line.

**D1 observation (10-25).** The Sol-medium coordinators' work orders left out the steps the Opus-written orders used to include: "graft build if graft/ is empty", and "first step: git merge the earlier lead's branch". Fixed in the templates: leads and coders build a missing graph themselves, and coordinators resume a request by merging, never by sending a lead into another worktree.

## Picks kept from Bob's sheet, and what to watch

| ID | Role | Primary / fallback | Why (Bob) | Watch for |
|---|---|---|---|---|
| K1 | repo-orchestrator | sonnet-5.5-xhigh / sol-6.1-xhigh | II 52 ≥ Opus high; cheaper per token | AA measured 60% more turns per task for Sonnet in Claude Code. Watch $ per hour against the Opus Orchestrator ($489 xhigh, $250 high over 6 days); A6 |
| K2 | repo-designer, spec-guard | opus-5.5-medium / sol-6.1-xhigh | Writing and judgment, where GDPval and Briefcase favour Opus | A6 (they ran at xhigh); $ per hour |
| K3 | security-reviewer | opus-5.5-medium / sol-6.1-xhigh | Cost. It was Opus high, but only $22 in 6 days | Findings missed downstream |
| K4 | integration-builder | sol-6.1-xhigh / opus-5.5-medium | Build and merge is terminal and tool work, where Sol leads | Build failures, promote time |
| K5 | change-reviewer | sol-6.1-xhigh / opus-5.5-medium | II 51 ≥ Floor 50, cheaper | **Time at the gate.** Opus high took 5.1 min. PASS/FAIL agreement with later stages (Kong, Nagatha) |
| K6 | port-mapper, test-writer, mechanical-coder try 1 and try 3 | as on disk | Measured cheap and fast, or unchanged | Test writer: Sol low is 3× faster but 5× the cost. If time becomes the goal, revisit |

## Direct mode and alias mode

- **Switching is one flag.**
  - `make agents MODE=direct` (the default) writes the real model ID into each agent file's `model:` line, for example `gpt-6.1-sol(medium)`.
  - `make agents MODE=alias` writes the alias instead, for example `zone-coordinator`. The proxy then routes it to the primary or the fallback in routing.csv.
  - The agent names, the `Agent(...)` lists and the template references are the same in both modes. Switching changes only the `model:` line (checked: the two builds differ in nothing else).
- **Agent files are now named by role**, not by model. Examples: `zone-coordinator`, `port-coder-2`, `port-coder-duel`. A name stays correct even when the proxy falls back. The model actually served is taken from each transcript's `message.model`.
- **Alias mode checks itself.** It refuses to build unless every agent name is in routing.csv, with the roster's level as primary and a fallback filled in. The same check runs on its own as `make check-routing`.
- **Start in direct mode (Bob, 10-25).** That gives time to program the proxy and to collect runtime data first. In direct mode, a quota-out doesn't switch to the fallback: calls fail or wait instead. So the fallback figures (A8, A9) only start once alias mode is on.

## Not decided yet

1. **Pre-flight, change reviewer, gauntlet specialists, workflow subagents:** whether faster turnaround or lower cost matters more. This depends on D3, K5 and A2.
2. **Rows to add to the roster:** the tooling lane, the aimodel lab lanes, the gauntlet specialists and the workflow subagents.
3. **The effort drift (A6):** it must be fixed for any staff measurement to be valid.
4. **Dropping 2 Claude accounts:** after A5 and A7 have been checked on at least a week of data.

## CTX1 first token check (10-25 22:07, 5.9 h after the restart)

Commands: `python3 -I spend.py && python3 -I ctxcheck.py && python3 -I ctxpair.py && python3 -I calibrate.py` (outputs ctxcheck.out, ctxpair.out, calibration.csv window=CTX1).

| team-moot | before (03:34–16:07, 12.6 h) | after (16:12–22:07, 5.9 h) |
|---|---|---|
| Total | $52/h | $89/h (+71%) |
| Standing sessions | $21.7/h | $37.7/h |
| Subagents | $30.2/h | $50.9/h |

Where the increase per hour came from:

- **Standing sessions, about +$16/h: context carry.** With no compaction window, Claude sessions run with about twice the context:

  | Session | Median prompt before | Median prompt after | Cost per call before | Cost per call after |
  |---|---|---|---|---|
  | Orchestrator (Sonnet) | 237k | 507k | $0.038 | $0.071 |
  | Kong (Opus) | 181k | 347k | | |
  | Tooling zone-coordinator (Opus) | 111k | 272k | | |

  Sol zone-coordinators went from a median of 94k to 119k. 187 of their calls were above Sol's 272k step, which added $6.72.
- **port-mapper, about +$12/h:** mostly the sweep step to Haiku max, which started at 14:39. Haiku max cost $0.68 per run before the restart (n=9) and $0.75 after (n=118). Its peak prompt went from 170k to 282k, and 96% of its cost is now billed at Haiku's long-context rate.
- **Other subagents, about +$8.5/h:** more work, with about 12 lead runs per hour against 10.5. Haiku seats in Sol lanes are no longer compacted at about 166k, so they run past 100k and pay 5×. test-writer went from $0.59 to $0.86 per run, with peaks of 139k → 253k. mechanical-coder Haiku went from $0.18 to $0.40.

**Did the bigger window help?** Same seat, model and effort, in the pro-only era, before against CTX1:

| Seat | Before | CTX1 | Cost |
|---|---|---|---|
| port-coder Sol medium, blocked | 71% (35/49) | 53% (10/19) | flat, $0.28–0.40 vs $0.37 |
| test-writer Haiku xhigh, blocked | 63% | 60% | about 2× |
| mechanical-coder Haiku high, blocked | 44% | 39% | about 2× |
| change-reviewer Sol xhigh, stop | 34% | 34% | 1.5× |

The port-coder result is suggestive but the samples are small. On the Haiku seats, no gain yet.

**1h cache verified.** For standing sessions, on the call after a gap of 5+ min:

| Model | Cached before | Cached after | Lost per call before | Lost per call after |
|---|---|---|---|---|
| Opus | 0.9% | 85% | $0.80 | $0.33 |
| Sonnet | 6% | 97% | | |

**Compactions:** subagent auto-compactions went from 159 (12.7/h) to 0.

**Knob check (2.1.307 binary):** a compaction window can be set per session (`autoCompactWindow`, `CLAUDE_CODE_AUTO_COMPACT_WINDOW`). I found no per-agent setting, so a cap set on a lane also caps every subagent in that lane.

**Sweep applied 22:14:**

| Seat | From | To |
|---|---|---|
| R1 request-lead | sol-high | sol-max |
| R2 preflight-checker | sol-high | sol-max |
| R3 test-runner | haiku-xhigh | sonnet-low |
| R4 port-mapper | haiku-max | sonnet-low |

The Haiku-max mapper question (cut it short?) is moot: it reached n=115.

**By token type** (`python3 -I ctxtypes.py` → ctxtypes.out; after window 16:12–22:2x, 6.2 h; team-moot $/h):

| Type | Before | After | Change |
|---|---|---|---|
| Cache read | $19.3 (88k/call) | $41.3 (144k/call) | **+$22.0** |
| Output | $11.4 (1.0k/call) | $21.3 (1.8k/call) | **+$9.8** |
| Cache write 5m + 1h | $15.1 | $15.5 | +$0.4 |
| Uncached input | $6.1 | $7.5 | +$1.4 |

- **Reads are context carry.** Standing sessions went from 134k to 245k per call. The orchestrator went from 232k to 518k, Kong from 176k to 344k, and the tooling zone-coordinator from 106k to 314k.
- **Output is mostly the sweep.** The mapper at Haiku max went from 1.9k to 5.5k per call ($1.06/h → $6.95/h), and the test-runner at xhigh from 0.8k to 1.8k. The rest is more specialist runs.
- **Writes are flat.** For standing sessions, $6.9/h of 5m writes became $6.9/h of 1h writes, with fewer write tokens per call (2.5k → 1.5k). So the 1h TTL added no write cost and removed most cold rebuilds.

## Request-level metric added (10-25 22:40): cost per delivered request

The per-seat numbers can't show whether a cheap seat makes the whole request cost more. Each subagent's meta.json records its parent (`parentAgentId`), so `reqtree.py` rebuilds every request: the lead run plus every run under it. For each request it records:

- the whole-tree cost, split by token type;
- the lead's outcome and the wall-clock time;
- the model-effort used in each seat, with re-runs and blocks;
- the lane and the task.

Retries are linked by lane and task name. Outputs are reqtree.csv and reqtree.out, and the poke script now runs it.

First results (team-moot since 10-24 00:18). "Delivered" means any attempt completed; $ is summed over all attempts.

| Era | Lead | Tasks | Delivered | $ per delivered task | $ per completed request | Median wall time |
|---|---|---|---|---|---|---|
| pro-only | **opus-medium** | 49 | **88%** | **$5.67** | $4.62 | 41m |
| pro-only | sol-medium | 14 | 64% | $6.20 | $6.11 | 23m |
| pro-only | sol-xhigh | 18 | 56% | $7.43 | $6.57 | 31m |
| CTX1 | sol-high | 51 | 55% | $8.98 | $8.91 | 39m |
| mixed-plan (cache broken) | opus-medium | 158 | 96% | $10.07 | $8.63 | 57m |

- **Reading:** Sol leads cost less per run but deliver less often. Per delivered task, the Opus-medium lead is the cheapest of the leads tested so far.
- **Caveats:**
  - CTX1 tasks are recent, and some will still be retried.
  - The work mix differs between windows. By lane, $ per completed request ranges from $3.6 (NeuronKit) to $15.3 (PersistenceKit), and coders blocked from 10% to 89%. So comparisons have to be made within a lane as the data grows.
- **The mapper now has a quality signal:** request outcome and re-maps per request.

| Mapper | Requests | Complete | Re-maps per request |
|---|---|---|---|
| haiku-medium | 76 | 61% | 2.7 |
| haiku-max | 46 | 43% | 2.3 |

  This is confounded: Haiku max ran alongside the Sol-high lead.

## v2 report (10-25) checked against data

The v2 session's report claims savings that haven't yet been measured on a real team. My reply is in SPEND-REPLY-to-V2-2026-10-25.md.

- **Watcher calls (v1):** `watchprobe.py` covers moot's standing sessions since 10-24 00:18 (46.8 h, $1,397).
  - Calls that run `codeteam watch`: 28% of calls, $597 (43%).
  - Pure watcher calls, counting reads and output only (the lower bound on what v2 saves): $155, which is **$556/week**.
  - Since CTX1: **$992/week**, because the bigger contexts are re-read on each watcher call.
  - The v2 report estimated about $100/week.
- **`warm_s`:** agreed at 3300 for teams on the 1h cache. Opus is 85% and Sonnet 97% cached after a gap of 5+ min.
- **Forge as the v1-vs-v2 test:** it has no v1 feature history (0 request leads, $43 in 46 h; `teamshape.py`). Its v2 launches also carry CTX1.
  - Use forge for v2 mechanism counts only.
  - Do cost per delivered feature on moot when it moves to v2, using moot's CTX1 window to separate the context and cache effect.
- **Era note (not in slices.csv, which is global):** forge moved to v2 at 22:44 on 10-25. `reqtree.py` labels forge requests after that point "v2+CTX1".
