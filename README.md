# codeteam (prototype)

Turns any git repo into a team of standing Claude sessions: one orchestrator, one owner per lane.

| Command | Does |
|---|---|
| `bin/codeteam init teams/<product>.toml --lanes A,B` | Creates `exchange` and `integration` (under `[land] v55` no `exchange`: an existing one is kept and left alone), the orchestrator, integration and lane worktrees (on a landing team, `[land] enabled`, and under `[land] v55` with or without `enabled`, no integration or exchange worktree; under `[land] v55` also no zone-folder lane worktree: each such lane gets its zone folder `workcrews/<lane>/` with ledger, scratchpad and `.claude`), the runtime home, channels, `.claude` links and role prompts. Refuses, before writing anything (`--dry-run` too), a manifest with a code package folder under no lane's path, naming each one (R-41). `--dry-run` lists each worktree init would create. Safe to re-run. |
| `bin/codeteam launch teams/<product>.toml [all\|orc\|LANE...]` | Opens each session in Terminal.app, 10 seconds apart. Resumes sessions that already exist. |
| `bin/codeteam status teams/<product>.toml` | Sessions, branch position against `exchange`, uncommitted files, last message |
| `bin/codeteam say teams/<product>.toml CHANNEL FROM TYPE TO TEXT` | Appends one channel line in the fixed format |

Design: `ddfactory/docs/analysis/CODETEAM_SPEC.md`. This prototype covers setup and launch only.

## Design notes

- `docs/design/subagent-waiting.md`: how agents wait for the agents they start (fork mode off, `run_in_background: false` for subagents, `bin/watch-agent` as the backstop). Read before changing any waiting rule in the role files.
