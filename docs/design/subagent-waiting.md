# How agents wait for the agents they start

Written 2026-10-28, after leads in team-moot were forced to hand back mid-wave and then sat stranded.

**Owners:**
- The agent catalog's role files: `sections/principles.md` and `templates/bilby-coordinate*.md`, `bilby.md`.
- This repo: `bin/watch-agent`, and each team manifest's `[env]`.

## The rule

| Who | How it starts agents | How it waits |
|---|---|---|
| A subagent: request lead, coder, pre-flight, reviewer, specialist | Agent with `run_in_background: false` | The call blocks and returns the child's report. |
| A long-running session: orchestrator, zone coordinator | Agent with the flag left out, so the lead runs in the background | Claude Code tells the session when the lead finishes, and the session stays free for its mail in the meantime. |
| Anyone whose Agent call still returns "Async agent launched" | (fallback) | `watch-agent <agent-id>` (default: the Bash limit less a minute; 540 s before 2026-11-05) inside the same turn; call it again on exit 4. |

**Every subagent:** never end your turn while something you started is still running. Call `SubagentHandback` once, when the work is done or truly blocked. A `[handback-send-enforce]` reminder is not an order to return.

## Why the settings are needed

### Fork mode turns the Agent tool background-only

Claude Code 2.1.232 and later turns fork mode on by default in interactive sessions. All codeteam sessions are interactive; they run in tmux or herdr. Fork mode:
- starts every Agent call in the background;
- removes the `run_in_background` option from the tool.

In 2.1.307 the launch decision forces the background when fork mode is on (`forceAsync`). Otherwise it uses the background whenever `run_in_background` isn't `false`.

| Evidence (team-moot) | Result |
|---|---|
| Subagent runs since 10-22 with `requestShape: background` | 100% |
| Agent calls on 10-28 that carried `run_in_background` | none of 494 |

### What we set

`[env]` in the team manifest: `CLAUDE_CODE_FORK_SUBAGENT = "0"`. It turns fork mode off, which brings `run_in_background` back. The role files' `run_in_background: false` then makes subagents block on their children.
- **moot:** set on 2026-10-28.
- **Other teams:** add it as they move to the same role files.
- **When it applies:** each session picks it up when it next starts.

### Why not `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`

It makes everything synchronous in every mode, including the orchestrator and coordinators. A coordinator would block on each lead for up to an hour and be unreachable for mail.

### Why `watch-agent` stays

Claude Code has open bugs where a parent never gets the "child finished" notice: #75043, #77950 and #81439. A lead waiting for that notice strands. `watch-agent` checks the child's transcript itself, so it doesn't depend on the notice.

## What happened, so it isn't repeated

| Date | What happened |
|---|---|
| to 10-26 | About 93% of request leads waited with `~/devlop/ddfactory/scripts/watch-agent.py`, which the role files told them to use. |
| 10-27 | The waiting rules were rewritten ("run builds in the foreground") and the ddfactory references removed as retired. The `watch-agent` block went with them. Nobody checked whether it was still in use. |
| 10-27 → 10-28 | Leads had no way to wait. They ended their turn, got the hand-back reminder, and returned half-done waves: 19 of 39 blocked leads. |
| 10-28 13:19 | A note told leads the reminder wasn't an order to return. They then waited for a notice that sometimes never came: 13 leads stranded. |
| 10-28 16:31 | `watch-agent` moved into this repo as `bin/watch-agent`, and the waiting block restored. |
| 10-28 16:49 | Role files changed: subagents start children with `run_in_background: false`; long-running sessions keep leads in the background. |
| 10-28 16:57 | `CLAUDE_CODE_FORK_SUBAGENT=0` set in moot's `[env]`. First lane restarted with it: NeuronKit. |

**Lesson:** before deleting a mechanism from the role files, count how often agents actually use it in the transcripts.

## How to check it is working

In `~/.claude/projects/<team project>/<session>/subagents/agent-*.meta.json`:
- Children started by a subagent (`spawnDepth` ≥ 2) should show `"requestShape": "foreground"`.
- Leads started by a coordinator (`spawnDepth` 1) stay `"background"`.

Leads should hand back finished waves. None should say "the harness made me hand back", and none should stay silent after their children have reported. The spend-analysis scripts `leadstop.py` and `whenprobe.py` measure both.
