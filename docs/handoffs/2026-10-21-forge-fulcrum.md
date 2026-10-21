# Handoff, 2026-10-21 15:10: from team-xxxx operations to Forge and Fulcrum

## The next goal

1. Read Forge's source (`~/devlop/forge`) end to end: what it is, how it builds itself from
   ddfactory (`~/devlop/ddfactory`, the wormhole/dispatch control plane), and where that
   approach is dated against how the codeteam teams now run.
2. Map what Fulcrum (`~/devlop/fulcrum`, branch `develop`, SwiftUI app, iOS 27 floor) needs to
   run as a codeteam team, using `codeteam/docs/design/team-contract.md` as the checklist.
3. Turn the gaps found in 2 into what Forge should learn (Bob: "adapting it to fulcrum should
   provide a lot of input to what forge should learn"). Forge does more than team-xxxx; keep
   what it does, change its direction.

Start with a read and a short findings report before proposing changes.

## The team model as it stands (read these first)

| What | Where |
|---|---|
| Zones v2 flow and its decision log | `codeteam/docs/design/zones-v2.md` |
| What is global and what is per team | `codeteam/docs/design/team-contract.md` |
| Roles, models, the two configurations and why each pair | `simple-machines-docs/shared/agent_catalog/roster.md` (Configurations section) |
| codeteam itself | `codeteam/bin/codeteam`, `bin/codeteam-rt`, `bin/zone-tool`, `share/claude-hooks/` |
| Team manifests | `codeteam/teams/{moot,aimodel,bench}.toml` |

Flow (Claude-lean, current):
```
Zone coordinator ............ Sonnet 5.5 high
└─ Request lead ............. Opus 5.5 medium   → Astra 6 xhigh
   ├─ Pre-flight ............ Sol 6.1 xhigh     → Opus 5.5 medium
   │  └─ Port-mapper ×2 ..... Haiku 5.5 medium  → Luna 6 max
   ├─ Test-writer ×2 ........ Sol 6.1 low       → Haiku 5.5 xhigh
   ├─ Coder, logic .......... Sol 6.1 xhigh     → Opus 5.5 xhigh
   ├─ Coder, mechanical ..... Haiku 5.5 xhigh   → Sol 6.1 xhigh → Opus 5.5 xhigh
   ├─ Reviewer .............. Astra 6 xhigh     → Opus 5.5 medium
   └─ Commit ................ request lead; zone coordinator squashes and pushes up
```
Switch to Standard at Friday 2026-10-24 14:00 (Claude top-up): swap the order on the roster's
`Claude:` lines per the Configurations table, `make agents`, install, restart lane coordinators.

## Lessons from 10-19..10-21 that Forge and Fulcrum should inherit

- **Acceptance is judged by content.** Work lands by squash, so ancestry and trailers miss it. A
  worktree's change is accepted when its own diff reverse-applies onto exchange. Accepted
  worktrees go at push-up; never-to-be-accepted ones (failed attempts, gauntlet losers, dead
  leads) go with their request once the winner is on exchange (ledger rows list every worktree
  cut for a request). Unaccepted work stays.
- **Agent worktrees live outside the repo store.** Claude Code's default put 88 worktrees (118 GB)
  inside the bare store. WorktreeCreate/WorktreeRemove hooks place them in `<lane>/requests/`.
- **Auto mode needs whole step kinds, not commands.** Every new kind of routine step got refused
  once until its line was added. `~/.claude/settings.json` `autoMode.environment` now has 11
  entries covering lane checkouts, codeteam/zone-tool lane commands, lead spawns (security code,
  mutation tests), request-lead worktrees, build output, scratchpads, generated output, lane setup,
  and reset/pull-down. Auto-mode context can only live in user settings.
- **Sessions keep settings and agent definitions from launch.** Compaction reloads CLAUDE.md and
  rules only. Any config change needs a restart of the sessions it affects (`codeteam sleep`, or
  the safe restart in `scratchpad/compact/restart.py`, which skips sessions with running agents).
- **A session cannot stop itself, and `/exit` is blocked by the background watcher.** Stop sessions
  from outside with `codeteam sleep <manifest> <name>`. Watchers now exit when their session dies.
- **codeteam's own commits are gated** (gate command in the manifest, run before commit-tree).
- **The orchestrator is reactive.** `codeteam patrol` (every 30 min) posts what needs acting on:
  idle with work, dead leads, serial work that could run in parallel, asleep with queued work.
- **Model bake-offs beat guesses.** Astra as request lead failed (ended its turn while subagents
  ran: 25% of runs committed vs 60% Opus). Port-mapper bake-off (6 requests × 2 ports, scored
  against the real change): Haiku 5.5 medium 96% recall, 94% precision, 2.4 min; Luna 6 max 89%,
  96%, 12.3 min; Luna 6 xhigh 81%, 88%; Haiku xhigh 97%, 95%, 7.5 min, twice the extra files.
  Gauntlets: code converges, coders differ on comments, anchors, parity and brief points.
- **Fixed prompt per role.** CLAUDE.md and always-on rules cut from about 19.6k to 4.9k tokens;
  role knowledge lives in agent files and on-demand skills.

## Open items

- **Bob to run:** `crontab ~/devlop/codeteam/saved/crontab-2026-10-21-globalize.txt` (wake and tick
  for every team, patrol every 30 min). Writing the crontab from a session hangs on a macOS prompt.
- **Standing-order check for Bob:** the worktree location is a WorktreeCreate hook and the gate-push
  fix is a hook change. The standing orders say "no hooks as a fix"; confirm these are acceptable.
- team-aimodel and team-bench still run copied agents and fleet rules, not catalog output;
  `claude_source` in their manifests should name their own catalog output.
- The 1-hour cache (`cacheTtl: 1h`) does nothing for main sessions; find the right switch.
- The rolling restart (`scratchpad/compact/roll.sh`, running until about 18:50) moves awake lanes
  onto the Opus lead and Haiku mapper as each goes idle.
- Bake-off: final scores land in `codeteam/scratchpad/mapbench/final-score.txt`; its scratch
  worktrees are removed automatically when the run ends.
- Quota (10-21 06:51): Claude ambientd Max 50%, ambientd Team 70%, the rest 0% until Friday 14:00;
  Codex Pro 88%, Plus 53%.

## How Bob works (keep doing this)

- Short reports. A question goes last, on its own, with a short explanation before it; never at
  the end of a wall of text.
- Act on fixes that get the system running; ask only for decisions that are his.
- Standing orders: no hooks or bypassPermissions as a fix; precise kills only, one process, no
  wildcards; never post in Bob's name; nothing types into Orc or the designer; agent briefs use
  positive instructions only; yes/no questions get yes or no.
- Jev and Luna: permitted text only, never the estate vault. The moot plugin is product: don't
  change it.
