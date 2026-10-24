# Handoff: role intelligence and spend analysis (codeteam), 2026-10-24

For a new chat picking up the question: **which model and effort should each codeteam role run on,
and what does each choice cost per delivered feature?**

**What this is built from.** It is rebuilt from the files, not from memory. This session's memory of
the earlier discussion is mostly a summary: "the roles and models discussion is with Bob later; the
proxy role-routing work belongs to a different session". Everything below was read from the files
named here on 10-24. Anything not found in them is marked as unknown.

## The question, and where it stands

Bob wants every codeteam role (orchestrator, designer, zone coordinator, request lead, pre-flight,
coder, reviewer, and so on) to run on the cheapest model and effort that is smart enough for the job.
He wants that judged by:
- intelligence (a benchmark score per model and effort; each role has a minimum it needs, its
  "Floor");
- time per task;
- dollars per accepted feature, measured on real team runs.

The work so far is:
- a role roster with floors and model ladders, plus a model table with cost, intelligence and
  minutes per model and effort, in the agent catalog;
- two configurations of the ladders ("Claude-lean" and "Standard");
- a priced analysis of every team transcript from 10-18 to 10-22, split by period, role, model and
  effort;
- a 10-minute token-burn log that is still collecting.

**Open:**
- **Score period E** (Standard, from 10-21 21:10) properly against A-D, and the periods after it.
  The handoff of 10-23 asked for this "about 10-24".
- **Hold the roles-and-models discussion with Bob.** This is pending; he deferred it on 10-23.

**Not this work:** the MiniLLM proxy's role routing ("role routing configurations"). Bob gave that to
another session; do not change or guess about the proxy.

## Where everything is

| What | Where |
|---|---|
| Role roster: duty, place in the flow, who starts it, `Floor:`, the `Claude:` ladder (up to 4 levels, escalation order), `Duel:`/`Judge:` for gauntlet seats, notes per role, the two configurations, and the Pareto lines (time vs intelligence, cost vs intelligence) | `~/dev_docs/simple-machines-docs/shared/agent_catalog/roster.md` (the file you edit) |
| Model table: vendor, family, version, effort, cost (per task), intelligence (bench score), minutes | `agent_catalog/models.csv` (16 rows: Luna 5.6/6, Haiku 5.5, Sol 6.1, Sonnet 5.5, Opus 5.5, Astra 6) |
| Vendors: model ID patterns. Codex models (sol, luna, astra, terra) run as Claude Code agent files through `claude-home` → MiniLLM, and effort reaches them only as a model-name suffix | `agent_catalog/vendors.md` |
| Tools | `agent_catalog/catalog.py`, `modelpick <role> [roundN] <vendor>` (what a role resolves to), `make agents` (builds agent files per persona × level into `build/`), `make frontier` (value frontier and proposed ladders for roles with a Floor), `make install DEST=<team>/team/claude/agents` |
| The priced analysis | `~/devlop/codeteam/scratchpad/usage/analysis.py` writes `runs.csv` (one row per session or subagent run) and `analysis.json` (periods, roles, transcript_totals) |
| Earlier focused analyses (same folder) | `cut.py` (effect of the 10-19 prompt trim and Sol as first coder), `compare.py` (before/after zones), `coord.py` (what zone coordinators did), `opus.py` (leadership xhigh and where Opus spends), `efficiency.py`, `rates.py` (hourly cost per team and model), `relearn.py` (time to the first productive action per role), `ladder.py`, `quality.py`, `luna*.py` / `mapper.py` (Luna vs Haiku port-mapper bake-off), `leads*.py` (request leads), `ttl*.py` (5m vs 1h cache TTL), `aim.py` (team-aimodel by role), `who.py`, `night.py`. Each script's docstring says what it measures; the `.out` files beside them are their last outputs |
| Live burn | `usage/burn.py` runs from cron every 10 minutes and writes `burn.csv` (per team) and `burn-models.csv` (per model: gpt-6-luna, gpt-6.1-sol, haiku-5-5, opus-5-5, sonnet-5-5) |
| Baselines | `usage/baseline-2026-10-22.json`, `baseline-exchange-2026-10-22.json` |
| Notes | `usage/overnight.md` (the 10-23 restart night, load and cap), `usage/plan-reconcile-2026-10-22.md` (lists "Reviewer Opus high, mechanical coder Haiku medium, staff high" as drafted from the models-effort analysis) |
| Bob's report doc on models, effort and loop design | claude.ai artifact `https://claude.ai/artifact/XWpGnqPyB7xuGq8L1EE5Z2` (linked from `scratchpad/HANDOFF-2026-10-23.md`; not readable from here; ask Bob to open or paste it) |
| Data the scripts read | Claude Code transcripts in `~/.claude/projects/*/<session-id>.jsonl` and `*/<session-id>/subagents/**/*.jsonl`. A team's names map to session ids, current plus `previous`, in `~/devlop/team-<x>/team/sessions.json`; launch flags such as `--effort` are in `team/launch/<name>.sh` |

## How the analysis prices things (analysis.py)

- **Prices** are per 1M tokens, as (input, 5-minute cache write, 1-hour cache write, cache read,
  output), from published API rates (BenchLM, 2026-10-21):

  | Model | Input | 5m write | 1h write | Cache read | Output |
  |---|---|---|---|---|---|
  | opus | 4 | 5 | 8 | 0.20 | 20 |
  | sonnet | 2 | 2.5 | 4 | 0.10 | 10 |
  | haiku | 0.10 | 0.125 | 0.20 | 0.01 | 0.50 |
  | haiku_big (long context) | 0.50 | 0.625 | 1.0 | 0.05 | 2.50 |
  | sol | 2 | 2 | 2 | 0.10 | 10 |
  | astra | 10 | 10 | 10 | 1 | 50 |
  | luna | 0.10 | 0.10 | 0.10 | 0.01 | 0.50 |

  Codex-family calls (sol, astra, luna) draw on the Codex quota, not Claude's. They are counted
  separately (`moot_codex_usd`).
- **The older scripts** use cost units instead of dollars: Opus 5, Sonnet 3, Haiku 1 per M input;
  writes 1.25× (5m) or 2× (1h); reads 0.1×; output 5×.
- **Roles** come from the agent file name, by regex in `role_of()` (request-lead, preflight,
  port-mapper, test-writer, change-reviewer, comment-reviewer, coder:haiku, coder:port,
  zone-coordinator, specialist), or from the session name (orchestrator, designer, integration
  builder, spec guard, security reviewer).
  - **Check this before using it.** `STAFFROLE` maps Kong to "integration-builder" and Nagatha to
    "spec-guard". That looks swapped: Kong is the guard and Nagatha the builder.
  - **Effort** comes from the agent name suffix or the launch script.
- **Periods:**
  - **A first cut:** 10-18 16:57 to 10-19 23:42.
  - **B trimmed + Sol coder:** to 10-20 17:15.
  - **C lean, Astra lead:** to 10-21 12:15.
  - **D lean, Opus lead:** to 10-21 17:21.
  - **H hang + recovery:** to 10-21 21:10.
  - **E standard (overnight):** to the time of the run (10-22 ~11:00).
- **"Accepted"** means requests landed: `Request:` trailers on the lanes' standing-worktree branches.
  `$ per accepted` is the period's moot dollars divided by that count. Push-ups to exchange are counted
  as well.

## What the last run showed (analysis.json, run 10-22 ~11:04; 3,316 runs)

| Period | Hours | moot $ | $/h | Accepted | $ / accepted | Push-ups | Lead runs | Lead commit rate | Lead median min |
|---|---|---|---|---|---|---|---|---|---|
| A first cut | 30.8 | 1,802 | 58.6 | 2 | 901 | 234 | 195 | 0.51 | 57 |
| B trimmed + Sol coder | 17.6 | 962 | 54.8 | 14 | **69** | 98 | 65 | 0.60 | 47 |
| C lean, Astra lead | 19.0 | 1,630 | 85.8 | 5 | 326 | 71 | 57 | 0.30 | 40 |
| D lean, Opus lead | 5.1 | 766 | 150.1 | 1 | 766 | 11 | 31 | 0.19 | 59 |
| H hang + recovery | 3.8 | 154 | 40.4 | 0 | n/a | 8 | 27 | 0.52 | 165 |
| E standard (overnight, partial) | 13.6 | 1,117 | 82.4 | 8 | 140 | 105 | 73 | 0.63 | 99 |

Totals across transcripts:
- opus $3,348 (5.7B tokens);
- astra $1,434 (0.24B);
- sol $901 (0.89B);
- sonnet $804 (2.0B);
- haiku $224 (3.3B);
- luna $15 (0.16B).

Biggest role lines (role, model, effort: runs, total $, median $ per run, median minutes, share that
committed):
- request-lead, opus medium: 388 runs, $737, $1.55, 64 min, 53% committed.
- request-lead, astra xhigh: 59 runs, $718, $4.59, 40 min, **29% committed**.
- change-reviewer, astra xhigh: 72 runs, $716, $5.49, 21 min.
- change-reviewer, opus medium: 222 runs, $258, $0.86, 4 min.
- zone-coordinator, sonnet high: 171 runs, $630, $1.33.
- preflight, opus medium: 300 runs, $438, $1.27, 5.5 min.
- preflight, sol xhigh: 115 runs, $395, $2.50, 21 min.
- coder:port, sol xhigh: 186 runs, $255, $0.79.
- coder:haiku, haiku xhigh: 422 runs, $139, $0.26.
- port-mapper, haiku medium: 237 runs, $14, $0.025 (luna max: 150 runs, $15, $0.095).
- Standing staff per session: orchestrator opus xhigh $449, designer $325, integration-builder $340.

What it says, as recorded in the roster's notes:
- **Astra as request lead failed** (10-21): it was expensive and its leads rarely committed. Astra is
  "Opus-equal on design and judgment, not on code", so it is kept for the lead and gate fallbacks,
  never a coder seat.
- **Sol low is about Haiku xhigh in intelligence:** fine for writing tests, not for coding.
- **Haiku medium beat Luna max for port-mapping** in the 10-21 bake-off (96% vs 89% recall, a sixth
  of the time).
- **The change reviewer moved to Opus high** (10-22): "the gate is where effort pays".
- **A failed coder unit climbs to a stronger model,** never to a higher effort of the same model.
- **The cheapest period per accepted feature was B,** with the trimmed prompts and Sol as first coder.

## The current ladders (roster.md, first level = normal)

| Role | Floor | Ladder |
|---|---|---|
| repo-orchestrator | none | opus-5.5-medium, opus-5.5-high (high for security work) |
| repo-designer | none | opus-5.5-medium, opus-5.5-high |
| zone-coordinator | none | sonnet-5.5-high, opus-5.5-medium |
| integration-builder | none | opus-5.5-medium |
| spec-guard | none | opus-5.5-medium |
| security-reviewer | none | opus-5.5-high, opus-5.5-xhigh |
| request-lead | none | opus-5.5-medium, astra-6.0-xhigh |
| preflight-checker | 43 | opus-5.5-medium, sol-6.1-xhigh |
| port-mapper | 34 | haiku-5.5-medium, luna-6.0-max (judged by preflight) |
| test-writer | 37 | haiku-5.5-xhigh, sol-6.1-low (judged by request-lead) |
| test-runner | 30 | haiku-5.5-low, haiku-5.5-medium |
| port-coder | 46 | sol-6.1-xhigh, opus-5.5-xhigh (duel: sol-6.1-xhigh vs sonnet-5.5-xhigh; judged by change-reviewer) |
| mechanical-coder | none | haiku-5.5-medium, sol-6.1-xhigh, opus-5.5-xhigh (judged by change-reviewer) |
| change-reviewer | 50 | opus-5.5-high, astra-6.0-xhigh |
| comment-reviewer | none | haiku-5.5-xhigh, opus-5.5-low (duel between them; judged by zone-coordinator) |

- **"Standard" configuration** has run since 10-21 21:10.
- **"Claude-lean"** is for when the Claude pool must last to a reset.
- **Real teams depart from the roster.** moot's `lane_coder` is `bilby-zone-sonnet-5-5-high` and its
  staff use opus agents (`kong-opus-5-5-medium`, `nagatha-opus-5-5-medium`). aimodel lanes run
  `bilby-lab` on sonnet-5-5 at a 300k window; bench lanes run `bilby-bench`; forge lanes run catalog
  zone agents.
- **The codeteam v2 smoke teams** (10-24) ran the orchestrator on sonnet-5-5 and the lanes on
  haiku-5-5, with no agent. Haiku lanes did small zone features well. That is cheap evidence worth
  adding.

## What changed since the last analysis (so the next one splits it right)

| When | Change | Effect on the data |
|---|---|---|
| 10-22 evening | All teams halted by Bob; build rebuild started | Gap: no team work |
| 10-23 | Context windows raised: aimodel lanes and Orc 300k (lanes had compacted up to 35×/day at 200k); moot Kong and Orc 400k; bench and forge 300k | Fewer compactions should mean less re-reading cost |
| 10-23 | Zone guard plus restored rules; the test flow (pre-flight picks tests, post-flight runs only changed functions' tests, no whole-suite reruns per step); the 5-second rule | Fewer, faster test runs per request |
| 10-23/24 | Build rebuild: Swift through the shared compile cache, Rust through sccache, per-worktree DerivedData | Less compile time per request |
| 10-24 00:18 → | moot: zone test-migration mission, 40 lanes (23 awake at 05:15, over the cap of 16) | A new period F with a different kind of work (migration, not features) |
| 10-24 01:01 / 01:17 | aimodel and bench relaunched on their modern layouts | New periods for them |
| 10-24 03:20-05:00 | codeteam v2 smoke runs (sandbox: smoke, smokerun, smokefab, smokefab2, fulcrumcopy) | Not team-moot. Exclude them from moot's numbers, or count them as their own experiment |

## Suggested next steps

1. **Re-run `analysis.py` with new periods.** E runs from 10-21 21:10 to the 10-22 halt. Add F (moot
   test migration, from 10-24 00:18) and aimodel/bench periods from their relaunches. Fix the
   Kong/Nagatha role names. "Accepted" for the migration means test-migration features pushed (22 by
   05:00) and approved, not `Request:` trailers. Decide that definition with Bob first.
2. **Bring `models.csv` up to date** if benchmark scores changed. Then run `make frontier` for the
   proposed ladders.
3. **Prepare the roles-and-models discussion for Bob:** one page per decision, with the cost per
   accepted feature, the commit rate and the intelligence margin over each role's floor. Ask one
   question at a time; he prefers that.
4. **Keep the proxy out of scope** (another session), except to note where a role-routing config would
   take effect.

## Working with Bob

- Keep messages short and plain.
- Ask one question at a time, with 2-3 sentences of context.
- Don't guess about systems you haven't read (the proxy most of all).
- Show the command behind every number.
- Record each choice made without him, with the alternatives you didn't take.
