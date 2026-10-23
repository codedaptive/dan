# Zones manual

Everything here runs from a shell and spends no tokens.

## 1. Agent catalog

Lives in `~/dev_docs/simple-machines-docs/shared/agent_catalog/`.

| File | What you edit |
|---|---|
| `roster.md` | One block per role: duty, place in the flow, who starts it, persona, and its `Claude:` levels (up to 4, in escalation order) |
| `vendors.md` | `family: vendor, model-ID pattern` |
| `templates/<persona>.md` | The persona's doctrine. `Agent(@role)` spawns by role; `{{role.round1}}`, `{{role.ladder}}` name agents |
| `sections/*.md` | Shared text added through `include:` |

```
make agents                               # build build/claude/*.md
make install DEST=<team>/.claude/agents
./modelpick coder claude                  # the ladder
./modelpick coder round2 claude           # one level
```

Approve a model: add its level to a role's line. Retire one: delete it. Then `make agents`.

## 2. Zone tool: `bin/zone-tool`, `zone/zone.mk`

A zone Makefile sets `TEST_CMD` and `EXCHANGE`, then `include <codeteam>/zone/zone.mk`.

```
make test          # run tests, write the test record
make test-status   # PASS / FAIL / stale against the current code
make warm          # copy-on-write clone of the exchange build cache
zone-tool init-docs <zone>       # SPEC, INTERFACE, TESTING, APPLIED_ADRS, CHANGELOG
zone-tool changelog "<sentence>"  # retired 2026-10-23: writes nothing; Kong writes the entry
zone-tool ledger add|stage|close <request>
zone-tool backlog <zone>         # one-line report for the RO
```

## 3. Session runtime: `bin/codeteam`

| Command | Run by | Does |
|---|---|---|
| `codeteam procreg <manifest> <name> --parent <pid>` | the launch script | records the session's claude PID in `team/registry.json` |
| `codeteam tick <manifest>` | cron, hourly | 3 h idle: `/compact`. 6 h: `/exit`, then an idle check, then a kill of the one recorded PID; build output cleaned |
| `codeteam wake <manifest>` | cron, each minute | a sleeping session with a message: `make warm`, fresh launch |
| `codeteam sweep <manifest>` | cron, hourly | removes request worktrees already squashed into the SWT (`Worktree:` / `Request:` trailers); posts the rest once |
| `codeteam nudge <manifest>` | cron, each minute | now only for sessions whose watcher is not running |

Sessions run `codeteam watch <manifest> <name> --timeout 1800` in the background at the end of every turn (role files say so). It wakes them on a message and every 30 minutes.

Cron lines to add, per manifest:

```
* * * * *  codeteam wake  <manifest>
0 * * * *  codeteam tick  <manifest>
5 * * * *  codeteam sweep <manifest>
```

`bin/codeteam-rt` holds the process helpers (PID checks, precise kill) and its own test harness: `tests/runtime/`.
