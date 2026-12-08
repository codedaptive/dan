# Team contract: what is global and what belongs to a team

A codeteam team is `codeteam/teams/<team>.toml` plus `~/devlop/team-<x>/`. This page
says which layer each piece of configuration lives in, so a fix made for one team
reaches every team. Started 2026-10-21; extend it as the contract grows.

## Global: every team, set once

| Piece | Where |
|---|---|
| Agent worktree location (WorktreeCreate, WorktreeRemove) | `~/.claude/settings.json` hooks; source `codeteam/share/claude-hooks/`. Team sessions get `<lane folder>/requests/<name>`; other repos get Claude Code's default `<repo>/.claude/worktrees/<name>` |
| Auto-mode context for lanes: lane checkouts, codeteam lane commands, zone-tool, starting request leads | `autoMode.environment` in each session's launch `--settings`: `$defaults` plus codeteam's one list, `AUTO_MODE_ENVIRONMENT` (`bin/land_v55/session/launch/_constants.py`), built by `bin/land_v55/session/launch/launch_settings.py` for both runtimes and written into the launch script by v1 `bin/land_v55/session/launch/write_launch_script.py` and v2 `v2/codeteam2/team/team_write_launch_script.py`, which takes it from `v2/codeteam2/team/team_seat_env.py`. Claude Code reads auto-mode context from user settings or `--settings`, so every team's sessions get the same list from codeteam |
| Allow rules for codeteam lane subcommands and zone-tool | `~/.claude/settings.json` `permissions.allow` |
| Cron: wake (each minute), tick (hourly :13), rotate (:07), sweep (:23) | One crontab line each, looping over `codeteam/teams/*.toml` |
| Status line: metrics, effort, open questions for the user | `codeteam/bin/codeteam-statusline`, set as `statusLine` in each session's launch `--settings` (v1 `bin/codeteam`, v2 `v2/codeteam2/team.py`) |
| The status line's metrics hook | the project's `.claude/hooks/capture-metrics.sh` when present; otherwise codeteam's one copy, `codeteam/share/claude-hooks/capture-metrics.sh` |
| codeteam's own behaviour: PATH for cron, gates on squash and push-up, accepted-worktree sweep, retire of approved features | `codeteam/bin/codeteam` |

## Per team

| Piece | Where |
|---|---|
| Repo, branches, lanes, staff, models, efforts, gate command | the team's manifest |
| Agents and rules | `~/devlop/team-<x>/team/claude/`, generated from the agent catalog (team-moot today; team-aimodel and team-bench still carry older hand-copied sets) |
| Hooks particular to the team's repo (make enforcement, house style) | the team's `team/claude/settings.json` |
| Registry, inboxes, `team.json`, ledgers | `~/devlop/team-<x>/team/` and each lane's `workcrews/<lane>/` |

## Open

- team-aimodel and team-bench: generate their agents and rules from the catalog instead of the copied fleet set.
- `claude_source` in a manifest seeds a team's Claude config once; it should name the catalog output for that team, not another team's worktree.
- `codeteam check-team <manifest>`: report where a team differs from this page.
