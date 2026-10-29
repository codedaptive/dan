repo:    codeteam / simple-machines-docs agent_catalog (team-moot as the test bed)
agent:   Claude (Bob's analysis chat, Claude desktop app; works through the Mac shell tool)
branch:  none. The catalog and team files are edited in place and not committed (Bob's 10-24 roster edits weren't committed either)
written: 2026-10-25T13:05-05:00
session: 1bd8a75e-c144-484b-b699-137f1155ba56. The id is taken from this chat's tool-result paths; an earlier path showed bfa53514-9ed7-41a2-9f92-d625317d683d

# Handoff: the model/effort calibration sweep on team-moot

## The job

This is the only job from here on (Bob, 10-25 13:00). Run the model and effort sweep on team-moot, and check it whenever Bob pokes.

**Why it exists.** Bob plans to move work to local AI and to cloud providers: Qwen, GLM, DeepSeek, and Grok (he has a Grok Pro plan). To predict which models will hold which seats, and at what cost, we measure how AA benchmark results carry over to real work. The test bed is real, dissimilar work as it arrives, not duplicate tasks. GPT (Codex) and Claude come first and are measured extensively. Grok follows as the third-leg spot check. Bob wants complete baseline data across the whole spread while the quota allows it, and to see the rate of improvement per effort step, even when a step is only "a little better".

**Where everything is.** All tools and reports are in `~/devlop/codeteam/scratchpad/usage/v3/`. The working copies are in the chat outputs folder: `/Users/bob/Library/Application Support/Parall/gamma-3p/local-agent-mode-sessions/a9cc1cb3/00000000/be6b8822/outputs/`.

**The poke procedure** (Bob defined it):

1. Run `python3 -I spend.py && python3 -I sweep.py`. Run long scripts through Terminal: `osascript -e 'tell application "Terminal" to do script "cd <dir> && ... ; exit"'`. The MCP shell runs at background priority and times out at about 30 seconds.
2. Read `sweep-status.txt`.
3. Run `python3 -I sweep.py --apply`. This switches every role whose current pair has reached its target.
4. Report to Bob, briefly: counts, stop rates with their CIs, $ and minutes, and what switched.

## The plan, in full

Source: `sweep-plan.json`. State: `sweep-state.json`.

**Targets per round:** every pair of a role to 10 samples, then every pair to 30, then every pair to 50. Roles advance independently.

**What counts as a sample:**
- a run in that seat, served by that model and effort;
- with a SubagentHandback report;
- not started within 5 minutes after a switch;
- for a pair: from 2026-10-25 02:30 on (Pro plan only);
- for a baseline: from 2026-10-24 00:18 on (after the Codex cache fix).

| Role | Seat | Pairs, in order | Baselines (counted, not rerun) |
|---|---|---|---|
| R1 | request-lead | sol-6.1-xhigh*, sol-6.1-high, sol-6.1-max, sonnet-5.5-high, sonnet-5.5-xhigh, sol-6.1-low, sonnet-5.5-medium | opus-5.5-medium, sol-6.1-medium |
| R2 | preflight-checker | the same list as R1, with sol-6.1-xhigh* current | opus-5.5-medium, sol-6.1-medium |
| R3 | test-runner | haiku-5.5-high*, haiku-5.5-xhigh, sonnet-5.5-low, sonnet-5.5-medium, opus-5.5-low, sol-6.1-low | haiku-5.5-low, haiku-5.5-medium, haiku-5.5-max |
| R4 | port-mapper | haiku-5.5-high*, haiku-5.5-max, sonnet-5.5-low, sonnet-5.5-medium, opus-5.5-low, sol-6.1-low, luna-6.0-xhigh | haiku-5.5-medium, haiku-5.5-xhigh |

`*` marks the current pair. The installs were R1 at 11:53, R2 at 12:16, and R3 and R4 at 12:46.

**After R1–R4:**
1. The change-reviewer sweep. Opus medium and high, and Sol xhigh, are already measured.
2. The zone coordinator. It is a standing session: switch it by typing `/model` and `/effort` over tmux, with no restart. Its model is set at launch, so a relaunch reverts it.
3. Grok spot checks in the seats it is predicted to suit.

**Status at 12:55:**

| Role | Pair | Samples | Result so far |
|---|---|---|---|
| R1 | Sol xhigh | 2/10 | 50% stop, too few to read |
| R2 | Sol xhigh | 8/10 | 12% RED [2–47%], $0.45, 6.8 min |
| R3 | Haiku high | 0/10 | |
| R4 | Haiku high | 0/10 | |

**Baselines:**

| Baseline | Result |
|---|---|
| Lead, Opus medium | 22% stop [13–34%], n=55 |
| Lead, Sol medium | 71% stop [54–83%], n=34 |
| Pre-flight, Sol medium | 25% RED [17–35%], n=87 |
| Runner, Haiku low | n=226, $0.007, 0.8 min |
| Mapper, Haiku medium | n=207, $0.037, 3.8 min |

## The rules Bob set

The full list, R1–R9, is in `decisions-2026-10-25.md`.

**Model selection:**
- Each role has a primary and a fallback, one Claude and one Codex. The fallback is for quota-out routing in the proxy, not for escalation.
- The primary is the best on price, performance and time.
- Coder tries escalate: each try is stronger than the one before.
- Opus only where Bob placed it.

**Model restrictions:**
- Sol max is excluded from coding (Bob: a poor coder). It is allowed in non-coding thinking seats.
- Sonnet medium and Sol low are excluded from coding. In non-coding seats they are candidates, and Sol low and Luna can duel Haiku.
- In a non-coding role, try `max` or `low` only after `xhigh` or `medium` has been tested in that same role (R7).

**Effort and switching:**
- Bob dials the effort of Orc-Moot and the Designer by hand: low to chat, medium to brainstorm, high for 1–3 h of work, xhigh overnight, max to decide and keep going. Measure those sessions per effort level.
- Sol's effort reaches the model only as a model-name suffix, for example `gpt-6.1-sol(high)`. `/effort` does not change it.
- Agent-file changes apply hot, within seconds to a few minutes. A subagent keeps the settings it started with. Launch-level settings (coordinator, Orc, staff) need `/model` and `/effort` over tmux, or a restart.
- `/effort` also saves the default for new sessions.

**Proxy:** the proxy is another session's work. Agent files are in direct mode (real model IDs). Alias mode, with fallback and affinity round-robin, comes once Bob programs the proxy: `make agents MODE=alias`. The agent names are the same in both modes. The aliases are the role names: `repo-designer`, `port-coder-2`, `port-coder-duel`, and so on.

## What was learned, and what failed

**1. Sol medium failed every seat that gates other work.**
- As lead: 29% of leads completed, against Opus's 72–82%.
- As pre-flight: 25–29% RED, against Opus's 11–18%.
- As zone coordinator: its briefs left out steps.
- **The failure mode.** It is literal. A doubt becomes RED or "ruling required", and the line stops. It halts by declaring itself blocked; only 15% of its reports ask a question.

**2. The benchmarks predicted it, but on the scores we under-weighted.**
- On the index (48), Terminal-Bench and AutomationBench, Sol medium looked equal to the Claude models.
- On the written-deliverable scores it was far behind: GDPval 1450 and Briefcase 1359, against Opus medium's 1585 and 1622.
- New floor for seats that gate other work (R8): GDPval ≥ 1540.
- That floor is necessary but not enough. Astra xhigh had GDPval 1557 and still failed as lead (79% blocked).

**3. Across seats, Codex models stop the line more than Opus.** For any new provider, the first thing to measure is its "stop-the-line" rate in a gating seat.

**4. Effort cost curve, Claude (effort-cost-curve-2026-10-25.md).**
- Lower intelligence burns more per effort step: Haiku ×3 tokens and ×5 time from medium to xhigh, then Sonnet, then Opus.
- Max scales with the size of the job:
  - The runner at Haiku max cost $0.04 and took 3.5 min, a win on a tiny job.
  - The mapper at Haiku max took ×9 tokens and ×57 time: 159 min.
- Sol at xhigh used fewer tokens than at medium. Its effort ladder is vendor-specific.
- AA's coding agent at max: Fable 5.1 used 6.0M tokens and 42 turns, against Opus's 14.5M and 146, Sonnet's 24.1M and 233, and Haiku's 16.1M and 114. That fits Bob's account that Fable was trained as an orchestrator.

**5. Things I got wrong earlier, now corrected:**
- **Codex cache misses.** They belonged to 10-18 to 10-23 only. Since 10-24 00:18, Codex caches 93–98%.
- **Staff "effort drift".** It was Bob's deliberate `/effort` tuning, not a fault.
- **Sol's slowness.** It was partly the Plus plan, now turned off. Sol pre-flight went from 34.9 s per call on mixed plans to 13.3 s on Pro.

**6. Fixed during the session:**
- The agent-effort guard: `codeteam/share/claude-hooks/agent-effort-guard.py`, added to the team-moot and team-aimodel `settings.json`. It refuses Agent calls that set `effort` or `model`. Sol coders had set `effort: max` on 212 test-runner starts. With the guard there were 7 refusals; each coder restarted in about 10 s, with no blocks.
- Template fixes: leads and coders now run `graft build .` when a worktree has no graph, and coordinators resume a request with `git merge worktree-agent-<id>`. Six early v3 leads had blocked on these.

## What is open

- **Task-size covariate.** Each sample records its lane. Zone size (files and lines) still has to be joined in `calibrate.py`. Bob wants lane preferences later: GLK is huge, QueueKit is small.
- **`ct-model` helper.** Proposed, not built. It would send `/model` and `/effort` over tmux and log each switch in `slices.csv`.
- **Era boundary.** Bob's new tmux/messaging system starts a new era when it goes live. Log its start in `slices.csv`.
- **Coder outcomes.** The outcome classification for coders is unreliable, because the reports don't parse. Use $, tokens and minutes until coders return a fixed status line.
- **Not yet in the roster:** the tooling lane (opus-medium, bilby-mid legacy), the aimodel lab lanes (sonnet high), the gauntlet specialists, and the aimodel workflow subagents.
- **Proxy discrepancies.** Reported in `proxy-discrepancies-2026-10-24.md`, with the item-1 correction. The proxy itself is another session's work.

## Where to pick up

1. On the next poke, run the procedure.
2. R2 (pre-flight, Sol xhigh) is closest to its target: it was at 8/10, so it will likely switch to sol-6.1-high first.
3. Check the R1 lead count. Lead starts pick up the new agent file per spawn.
4. Before reporting, re-check any file, commit or process the status names. They change while the teams run.
