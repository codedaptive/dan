# codeteam v2: what ran overnight and what it showed (2026-10-24, 03:20-05:00)

Everything ran on the made-up smoke project (`~/devlop/sandbox/smoke-project`, team folder
`~/devlop/sandbox/team-smoke`). Nothing touched moot, aimodel, bench, forge or fulcrum, apart from
one shared-file change, listed at the end.

## 1. herdr's building blocks, checked by hand first

| Check | Result |
|---|---|
| A Claude session started through your claude-home launcher, in a herdr pane | detected as `claude` within seconds |
| Name it, prompt it, wait for the turn | `agent rename`, `agent prompt --wait` returned `idle` after the answer |
| A permission dialog | state `blocked` at once; `agent prompt` refused (`agent_blocked`) without typing; Esc cancelled it |
| /exit | the agent left; the pane returned to its shell |

## 2. The smoke team on codeteam v2

Orc-Smoke (Sonnet 5.5) and two zone lanes, alpha and beta (Haiku 5.5), with a lane cap of 1, so
only one lane can be awake at a time.

| Run | What happened | Time |
|---|---|---|
| Task 1: specs ahead of code (alpha: empty-list errors, median; beta: empty summary, median in summary, which needs alpha's median) | Orc split it into two features; beta raised the cross-zone dependency with a `file:line` citation; alpha landed first; beta followed; Orc reported DONE to you with the commits | about 6 min |
| Task 2: new spec items (alpha: mode; beta: mode in summary), each zone updating its own spec | under the cap of 1: alpha woke, worked, went idle, was sent /exit after a minute, then beta woke and finished | about 9 min (including my fixes) |
| Driven compaction | `codeteam2 compact-now` queued /compact and the resume line; the loop typed /compact when Orc was idle, and the resume line after the compaction turn ended | under 1 min |
| Deliberate block: alpha asked you a question (its question tool) | herdr showed `blocked`; after 1 min the loop sent Orc-Smoke a NOTE and showed a herdr notification; I answered in the pane; alpha reported your answer | as designed |
| herdr server restart (`herdr server stop`, then `codeteam2 up --resume`) | herdr restored the layout (same workspace, tabs, panes and labels); Orc came back with `--resume` and answered from its own memory what tasks 1 and 2 had landed; the loop restarted | about 20 s |

On main after the runs: 5 commits, one per feature (`git -C ~/devlop/sandbox/smoke-project log main`),
and the full suite passes (11 tests). Main is local only; Orc noted itself that origin was not pushed.

Counters from the run: 37 team messages. 12 were delivered as prompts by the loop and 18 were read
through `watch` before that path was closed (see finding 4). There were 9 session starts, 6 /exit
swaps and 5 exits answered automatically.

## 3. What the runs found, and what changed because of it

1. **The cap was bypassed by the orchestrator's own `launch`.** Its role file tells it to launch lanes,
   and both lanes started past a cap of 1. Now `launch` only asks for a lane and the loop starts it
   within the cap (`--now` overrides); lanes over the cap that sit idle are sent /exit.
2. **/exit stops on a dialog when background work runs** (a lane's mail watcher): "Background work is
   running... 1. Exit and stop tasks". The loop now recognises exactly that dialog after its own /exit
   and answers it; any other dialog is left for a person.
3. **A prompt typed during a session's first moments was lost.** herdr showed the fresh session idle
   before its startup turn began. The loop now waits for the first turn, and a prompt that starts no
   turn within 25 s is put back (up to 3 tries, then held with a NOTE to the orchestrator).
4. **Messages read through a tool's output are, rightly, not trusted.** A lane read a request in
   `watch` output and refused to act on it: it came "through a tool result rather than as a
   [codeteam] prompt". So in v2 messages reach a session only as `[codeteam]` prompts from the loop.
   `watch` (kept for v1 role files) now only says that mail is waiting. This is a strong argument
   for moot push: it delivers into the session's input, which is the channel the model trusts.
5. **The orchestrator looked for a message in v1's channel logs** and did not find it. v2 now also
   writes every message to the v1 channel log in v1's format; there are still no inbox files.
6. **Startup dialog:** "Allow external CLAUDE.md file imports?" stopped Orc-Smoke at launch (its
   `.claude` links point outside its folder). herdr showed it blocked within 3 s. v2 now approves
   each session folder for trust and for those imports before starting it.
7. **Messages to Bob** were routed to the orchestrator (no session is named Bob). They are now kept for
   you, shown by `codeteam2 status`, and raised as herdr notifications.
8. **A blocking watcher with the old code kept grabbing mail** after a fix, because it was a
   long-running process loaded before the change. That's worth remembering for any live upgrade: stop
   the watchers (`pkill -f "codeteam2 watch"`) after changing `cli.py`.

## 4. Not as planned

- **`mcp = false` did not keep the smoke sessions out of the moot memory estate.** The mootx01 plugin
  is a global Claude Code plugin, so it loads regardless of `--mcp-config`. The smoke sessions filed a
  few memory pairs (subjects with "smoke", "alpha", "beta"). Turning it off for a team would need the
  plugin disabled in that team's settings; I haven't done that.
- **The stop hook's "no moot note filed" reminder fired for the lanes**, as in v1. That's expected.
- **Not done tonight:**
  - the fulcrum copy (phase 7);
  - events instead of polling;
  - the moot push transport, which waits on moot.

## 5. The one change outside v2

`share/claude-hooks/zone-guard.py` now calls `$CODETEAM_BIN` for `say` and `compact-now`, falling back
to v1's `codeteam` when it is unset, which is the case for every v1 session. Its tests still pass. The
running v1 teams are unaffected.
