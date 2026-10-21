# Zones v2 — working design (not built)

Status: design under discussion with the user, 2026-10-17. Nothing here is implemented yet.

## Goal

A monorepo run by zone experts:

1. A zone accepts a repo objective and dispatches the work into the system.
2. A zone never rediscovers how it works.
3. A lead and its coders know only the files and functions they work on.

| Guarantee | Mechanism | Metric |
|---|---|---|
| Objective in, work out | Orc-Moot splits a repo objective into zone objectives using the zone directory (moot) and graft blast; each zone turns its objective into work orders | Objective to first dispatch: calls and time |
| No rediscovery | Zone pack compiled at freeze from moot facts and zone docs; thaw card; facts filed when learned | Relearn cost per thaw |
| Need-to-know | The work order carries the slice: target files and functions, neighbour signatures, test vectors, gotchas for those files, acceptance command | Reads outside the work order's file set per unit; each one is a work-order gap fed back to the coordinator |

### Work order contents

| Section | Source |
|---|---|
| Objective and acceptance | Coordinator |
| Target files and functions, with line spans | graft blast + skeleton |
| Neighbour contracts: signatures of callers and callees only | graft callers / skeleton |
| Test vectors and the acceptance command (`make zone-test`) | Coordinator, zone TESTING |
| Gotchas for these files | Moot facts filtered by file |
| Rung or gauntlet pairing | Calibration fact |
| Worktree path | codeteam |

## Why

Measured over 28 hours of the zone rollout (2026-10-16 05:00 to the halt), API-equivalent:

| Node | Share | Note |
|---|---|---|
| Zone coordinators (standing, Opus) | 30% | 61% of all output tokens; ~3,400 wakes, most of them 30-minute keep-warm |
| Request leads (Opus) | 26% | Wrote 36% of all code lines |
| Orc-Moot | 10% | 467k average context |
| Kong | 6% | Per-push gate for every lane; 491k average context |
| Coders (all rungs) | 11% | 47% of code lines |
| Testers | 1% | 14% of code lines |

Opus 87% of spend. About $24 per request. A Max plan lasts about two days at this rate.

The biggest cost is start-up and orientation: every wake rebuilds or re-reads what the session knew before.

## Principle

Two kinds of knowledge, each with one holder:

| Knowledge | Holder |
|---|---|
| The big picture: product map, features in flight, rulings, which zone owns what | Orc-Moot and the leadership team |
| Zone expertise: SPEC, INTERFACE, code map, gotchas, build and test behaviour, what was tried | The zone coordinator |

Getting that knowledge into the model at "go", cheaply and the same way every time, is the central problem.

## Tree

```
The user
└── Orc-Moot + leadership (Kong: per-feature audit · Designer · Perkins · Nagatha: integration)
    │   feature brief ↓                      ↑ one line: DONE / BLOCKED / ruling needed
    └── codeteam (mechanical: routes mail, wakes and freezes zones, sweeps, compile queue)
        └── Zone coordinator — mini-designer and orchestrator — owns the zone — woken per feature
            │   work order ↓                 ↑ sign-off: change + test record + review notes + learned facts
            └── Lead — senior coder — one worktree
                ├── pre-flight
                ├── coder: Claude subagent rung or codex exec
                ├── judge (gauntlet mode only)
                └── post-flight
```

## Duties

| Node | Does | Hands up |
|---|---|---|
| Orc-Moot | Finds the zones a feature touches (zone directory in moot + graft blast). Wakes only those zones. Tracks the feature on a board file | Rulings and priorities |
| Zone coordinator | Owns SPEC, INTERFACE, ADRs, CHANGELOG and zone memory. Turns a feature brief into a work order. Checks conformance of the signed-off change. Squashes and pushes | One line to Orc-Moot |
| Lead | Takes one work order. Sends pre-flight, then the coder, then post-flight. Reviews the code. Rules in a gauntlet. Signs off | Sign-off to the coordinator |
| Pre-flight / post-flight | Baseline before; verdict after | To the lead |
| Coder | Does the work | Diff, test record, learned facts |
| Judge | Diffs two gauntlet versions; one verdict line | To the lead |
| Kong | Audits per feature at integration, plus samples and cross-zone issues | To Orc-Moot |

## Worktrees

| Worktree | Belongs to | Lifetime |
|---|---|---|
| Standing worktree, one per zone | Zone coordinator | Permanent |
| Request worktree, cut from the standing worktree head | The lead; pre-flight, coder, judge and post-flight all work in it | One work order |
| Coder worktree, cut from the lead's head | One coder, gauntlet mode only | Until the ruling; the sweep removes it |

At any moment the lead's worktree holds one actor, three on the same thing, or two on different things.

## Lead modes

Normal: pre-flight → coder → post-flight, all in the lead's worktree.

Gauntlet:
1. Pre-flight once; its baseline is the common ancestor.
2. Two coders, each in its own worktree (two rungs or two vendors).
3. Judge returns one line:

| Verdict | Method |
|---|---|
| KEEP A / KEEP B | The lead takes that side's change |
| COMBINE by-file | git takes each named file from its side; no model |
| COMBINE by-hunk | A Haiku coder applies the named hunks |
| REWORK winner | The winner's coder goes back with what to add |

4. Post-flight on the kept version. Each ruling is a duel record: zone, work type, engines and rungs, verdict, reason, cost and time per side.

Decision overhead per gauntlet: judge + ruling ≈ $0.25–2; with the second coder ≈ $3–6.

## Coder calibration per zone

Purpose: each zone learns, per work type, the cheapest coder rung that still wins.

- Pair neighbouring rungs; move down while the cheaper one wins or ties; settle after 3 agreeing results.
- Re-check every N requests, on a SPEC version change, or after a post-flight failure.
- One moot fact per zone and work type, linked from the zone's thaw card.

## Freeze and thaw

| Layer | Lives in | Written | Read at thaw |
|---|---|---|---|
| Identity | Role file + moot identity memory | Once | First line of the boot |
| Zone truth | Zone docs + moot facts | When a change lands | On demand |
| Code map | graft, cloned warm | Refreshes itself | Queries |
| Learned facts | Moot facts tagged with the zone, filed when learned | Continuously | Recalled by topic |
| Work state | Ledger + one thaw-card memory per zone | Every freeze | One fetch |
| Lead and units | Work-order file + unit table, linked from the thaw card | At freeze or unit end | When that unit resumes |

Thaw rule (Opus, cache read 0.1×, 1-hour write 2×, boot context ~50k):

| Context | Gap | Thaw by |
|---|---|---|
| ≤ ~200k | < 1 hour | `--resume` the same session or subagent |
| > ~200k | any | Boot from the card |
| any | > 1 hour | Boot from the card |

Break-even calls after thaw ≈ 20 × boot / (context − boot). At 146k resume pays for ~10 calls; at 800k boot wins after ~1.

Metric: relearn cost = calls and tokens between thaw and the first productive action.

## Reporting up

Results travel as return values, sign-offs and one-line reports. Status lives in files (ledger, board, hourly digest). Messages carry decisions only. No standing process waits; no keep-warm wakes.

## Token principles

- Coordination layers stay thin and wake on events.
- Coding goes to the cheapest proven rung; Codex is a rung on the same ladder.
- Contexts stay small: one work order per lead, compaction at 200k, fresh thaws, 1-hour cache for waiters.
- Build output, graft and the compile queue are mechanical.

## Baseline: relearn cost (measured 2026-10-17)

From each start (launch, resume, compaction, subagent spawn) to the first productive action
(Agent dispatch, Edit/Write, a message, a commit), team-moot, 2026-10-16 05:00 to the halt.
Script: `scratchpad/usage/relearn.py`.

| Role | Starts | Median calls before work | Median $ per start | Median start context | Share of role spend |
|---|---|---|---|---|---|
| Request lead | 251 | 14 | 1.32 | 76k | 31% |
| Coder | 290 | 13 | 0.35 | 75k | 41% |
| Reviewer | 41 | 19 | 1.53 | 61k | 74% (reading is its work) |
| Zone coordinator | 122 | 6 | 0.66 | 64k | 11% |
| Pre-flight | 44 | 2 | 0.49 | 64k | 54% |
| Tester | 66 | 12 | 0.27 | 37k | 44% |
| Orc-Moot | 3 | 91 | 9.19 | 93k | 5% |

Orientation is 27% of all spend ($1,394 of $5,206).
Coders and leads orient mostly by Read, graft, search and git: they rediscover what the work order could carry.
Every spawn starts at 60–90k tokens before any work: the fixed prompt (agent file, project context, tool list).

## Forks (evaluated)

A fork inherits the parent's system prompt, tools, model and history. Its first request reads the parent's cache.

| Use | Verdict | Reason |
|---|---|---|
| Lead as fork of a primed per-zone master | Held | Cost swings with master size and cache warmth |
| Pre-flight as fork of the lead | Fits when the lead's context is small | Short run; inherits the work order |
| Coder as fork of the lead | Fits only when the calibrated rung is the lead's model | The model carries: a fork of an Opus lead runs on Opus; it rules out rungs and Codex |
| Post-flight and judge as forks | Rejected | They need independence from the lead's view |
| Lead stepping in as senior coder | Fits | Same model either way; keeps the lead's main context clean |

Coder orientation is removed by the work order (files, contract, gotchas, test vectors), not by forking.

## Decided

| Decision | Reason |
|---|---|
| Agent worktrees are created in `<lane folder>/requests/<name>`, never in the repo store (WorktreeCreate and WorktreeRemove hooks in the team's settings; source in `share/claude-hooks/`) | Claude Code's default puts `isolation: "worktree"` worktrees under the repository's `.claude/worktrees`, which for linked worktrees of the bare store is the store itself: 88 worktrees and 118 GB on 2026-10-21. The hook makes the same git worktree, on the same `worktree-<name>` branch from the session's HEAD, outside every working tree; the remove hook drops only empty ones and leaves the rest to the sweep |
| Messages are never typed into a session's tmux pane (`codeteam nudge` retired) | The typed line lands in the middle of the user's own typing and submits it as a partial message. Delivery must reach the session without touching its input line. |
| tick types `/compact` and `/exit` into every session except Orc and the designer; those two get the idle check and a precise kill | The user types only in Orc and the designer. Elsewhere `/exit` ends a session cleanly. |
| Questions for the user go to Designer-Moot and wait in one questions file. The user's status bar shows `Question: <oldest open question>`; agents carry on without reminding the user. The user asks about a question when the status bar shows one. | Reminders are self-talk: each one costs a turn on a large context and interrupts the user. The status bar is read by a script, at no token cost. |

## Open

1. Does the lead's own review replace a separate reviewer, or stay for some change classes?
2. Lead per work order, or one standing senior coder per zone?
3. Model per layer: coordinator, lead, judge.
4. Moot estate per team, or shared with a zone tag.
5. Who files learned facts: each agent, or the coordinator after review.
6. Orc-Moot's zone directory: built from zone docs, or kept by Kong.
7. Long-context pricing above 200k for Opus 5.5: check before setting limits.
