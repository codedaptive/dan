# Overnight setup pass — 2026-10-14

Scope: the setup of the three codeteam teams, not their coding work. Sources: every session transcript (23 sessions with transcripts; 29 Moot lanes not started yet), every channel, and the three orchestrators' reorientation reports.

## State at the end of the pass

| Team | Running | Dark (finished, stopped) | Not started |
|---|---|---|---|
| team-moot | 6 | 9 | 29 (Orc-Moot holds the next batch for you) |
| team-bench | 1 | 2 | 0 |
| team-aimodel | 2 | 3 | 0 |

## Setup problems found and fixed

| # | Problem | Fix | Takes effect |
|---|---|---|---|
| 1 | Sessions got the system Python 3.9; codeteam, the bench harness Makefile and the lab tests failed | codeteam re-runs itself under Python 3.11+; launch scripts put Homebrew first on PATH | codeteam: now. PATH: each session's next start |
| 2 | "Arm a Monitor" fails where the Monitor tool is missing; sessions built their own watchers and read markers | New `codeteam watch MANIFEST NAME`: waits for lines from others, prints them, records them in `ledger/seen.json`, exits. Roles use it | Now for new and restarted sessions; announced on all three Generals |
| 3 | Auto mode refuses lanes creating `CLAUDE.md` links ("Self-Modification") | New `codeteam link-guides MANIFEST` makes and commits the links under each lane's name; the lane first task no longer includes the step | Ready; not run (Orc-Moot proposed batching it at the end; your call) |
| 4 | Lanes looked for data links inside their worktree | Role files list the session links and where they sit | Now |
| 5 | Lanes couldn't stop themselves (fixed earlier tonight) | Lane `sleep` cleans and asks its orchestrator; orchestrators stop lanes | Working: 14 lanes went dark this way |
| 6 | Shared auto memory: every Moot worktree loaded ~290 old benchmark memories | Each session's own auto memory in its ledger (`autoMemoryDirectory`) | Each session's next start |
| 7 | Claude Code's internal temp in `/private/tmp` | `CLAUDE_CODE_TMPDIR` points at each session's scratchpad | Each session's next start |
| 8 | `repo-layout.md` still named Moot's old checkout path | Fixed at the source (docs repo `06522a2`: path, plus rows for moot-ee-bench and ai-model-lab, plus a note on team folders) and in the four copies sessions read. Same fix in the `codex-security-hardening` skill | Now |
| 9 | team-aimodel README miscounted old-path files | Corrected: 24 files name the old develop path; most fact-filter-sandbox hits are frozen history and stay; 6 files name the gone lab pin | Now |
| 10 | An external assistant's `watch` would write into its own home | Its read markers live in `team/` | Now |

codeteam commits tonight: `863cc3e` through `1cbed30`. Tests: 64 of 64.

## Not fixed: needs you

### Restarts

The running staff (Orc-Moot, Nagatha, Kong, Perkins) and running lanes still have the old PATH, shared memory and temp folder until their next start. Dark lanes get the fixes when they wake.

### Decisions the orchestrators are waiting on

| Team | Decision |
|---|---|
| Moot | Run `link-guides` now, or at the end of the lane rollout (Orc-Moot recommends the end) |
| Moot | mootai: FactExtractionKit takes `1026c9faf` alone; who owns the installer files no lane covers |
| Moot | The remaining 29 lanes: one at a time, as you suggested |
| Moot | Point the fleet sync at the team `claude/` homes, so they track the canonical agents |
| Bench | How publication works now that the EE projector stays in EE |
| Bench | The pending answer-key and ConvoMem rulings from the benchtune handoff |
| Bench | Where the old benchtune ledger rows live (still in the AI lab's WORK_LEDGER) |
| AI lab | Re-index the lab store to repo-relative paths (every train/measure is blocked until then) |
| AI lab | The models volume: keep `/Volumes/llm_models/hf` with `KGF_MODELS` as the override, or a per-machine default |
| AI lab | One home for the coordination records (repo `records/coordination` or `ai-model-lab-runs`) |
| AI lab | Which Moot pin the tests read (all recommend `moot/current` via `MOOT_CHECKOUT`) |

### Designer-Moot

Its first design item: split the repo-root `CLAUDE.md` into shared rules and role sections; every session reads the Bilby-coder text today. A designer stance file belongs in the canonical agents.

## For wiring the Backporter into the signals

| Fact | Effect |
|---|---|
| It already runs its own watch loop (BACKPORTER.md step 9, "re-arm the watch") | The loop can call `codeteam watch ~/devlop/codeteam/teams/moot.toml Backporter` |
| That watch covers its channel (`team-moot/team/Backporter.log`) and Moot's General | Nagatha's `promote` posts PUSHED to General, so a promotion to develop wakes it |
| Its read markers live in `team-moot/team/Backporter.seen.json` | Nothing is written into its home |
| Its gate `check-doc-signposts.py` expects `CLAUDE.md` links beside `AGENTS.md` | `link-guides` produces exactly those |
