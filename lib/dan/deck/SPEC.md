# SPEC

What the deck must do. Changes come from the user and the repo-orchestrator.

## Interface: what other zones may rely on

The deck's public surface: `collect`, which reads every source the dashboard shows into one snapshot dict, and the
snapshot it returns.

### dan.deck.collect.snapshot.collect

The program builds the inputs with `codeteam2.deck_ports.deck_ports()` and calls
`dan.deck.collect.snapshot.collect(ports, ...)`. The result is plain JSON data (str paths, epoch floats,
ints, bools, None). `codeteam2 deck --json` prints one snapshot.

`collect(ports, names=(), *, teams_dir=None, now=None, herdr=None, ps_text=None, lsof_text=None, queue_dir=None, queue_conf=None,
metrics_dir=None, projects_dir=None, cache=None, thresholds=None, tasks_dir=None, state_dir=None)`

Every keyword is optional. A falsy value (`None`, `""`) takes the default for every keyword except `teams_dir` and `ps_text`, which take it only when `None`; `now` is defaulted only when `None`. Every folder defaults to the live one; a test
over a fixture passes its own. A path given as an argument (`teams_dir`, `queue_dir`, `queue_conf`, `metrics_dir`,
`projects_dir`, `tasks_dir`, `state_dir`) or by a variable (`$CODETEAM_QUEUE_DIR`, `$CODETEAM_QUEUE_CONF`,
`$CLAUDE_METRICS_DIR`, `$CODETEAM_DECK_LOG`) may start with `~`, read as the user's home; so may a manifest's `repo`
and `worktree_root`. An unknown `~user` in the path arguments, these variables or a manifest's `repo` stays literal and does not stop a refresh. A path holding a NUL is read unexpanded and does not stop a refresh; a queue folder holding a NUL (given, `$CODETEAM_QUEUE_DIR`, or a manifest repo) is left out, as a missing folder is. No default names a fixed user's folder: each home default is under the running user's home.

- `names`: team names (manifest file stems) to show. Empty (the default) shows every manifest. It filters only
  `teams`; `savings` places lines under every manifest's team whatever `names` is.
- `teams_dir`: a folder whose `*.toml` are the only manifests. Default: for each team name `<x>` (a stem in `<CODETEAM_HOME>/teams/*.toml` or a `~/devlop/team-<x>` folder), the first found of
  `~/devlop/team-<x>/team/manifest/<x>.toml`, then `<CODETEAM_HOME>/teams/<x>.toml`, then
  `~/devlop/team-<x>/design/*/teams/<x>.toml` (first in sorted order).
- `now`: epoch seconds the snapshot is as of. Default: `ports.clock.now()`.
- `herdr`: an object with `run(*args)`, serving every herdr session. Default: a `Herdr` for the session named by
  `dan.paths.new_stored_names.NEW_STORED.session` (`codeteam` today); a team whose manifest names another session
  fetches its own. The deck's `--pane` mode also opens this default session.
- `ps_text`: the text of `ps -axo pid,etime,args`. Default: the deck runs `ps` itself. A `ps_text` the caller gives is
  parsed on every call.
- `lsof_text`: `lsof -Fpfn` field output to associate cwd and open zit lock files with the supplied `ps_text`. It is used when `ps_text` is supplied; otherwise the live `lsof` result is used.
- `queue_dir`: a build queue folder, or a list or tuple of them, read in that order and only those. Default:
  `$CODETEAM_QUEUE_DIR` (one folder, or several joined by `os.pathsep`), else `run/queue` under the codeteam checkout
  and then `<repo>/run/queue` for each manifest's top-level `repo` (of the manifests `teams_dir` gives) naming a
  folder not already listed; a manifest that cannot be read or has no `repo` adds none. A relative `queue_dir`,
  `$CODETEAM_QUEUE_DIR` or manifest `repo` resolves against the process's working folder.
- `queue_conf`: the first queue folder's config; a caller-supplied value takes precedence. Default:
  `$CODETEAM_QUEUE_CONF`, else `queue.toml` in that folder's parent. The default is resolved by
  `dan.paths.queue_conf_path`. For either the caller's value or the default, a relative path is joined to the deck
  ports' working folder. A leading `~` expands as the build queue expands it: an unknown `~user` stays literal and
  does not raise. Every other folder reads `queue.toml` in its own parent. Each runner's state is read from
  `queue-runner.json` in its folder's parent.
- `metrics_dir`: the status-line logs (`<name>.jsonl`). A supplied value takes precedence; otherwise the default is
  `$CLAUDE_METRICS_DIR`, else `~/.local/state/ccdan/statusline`. The old `~/devlop/ddfactory/control/gauntlet/statusline`
  location is not a fallback.
- `projects_dir`: Claude Code's transcripts folder. Default: `~/.claude/projects`.
- `cache`: a `collect.Cache`, kept by the caller between refreshes so each refresh reads little. Default: a fresh
  `Cache`, which reads every source once.
- `thresholds`: overrides of `model.THRESHOLDS`, key by key (`stall_s`, `blocked_alert_s`, `heartbeat_red_s`,
  `disk_red_gb`, `child_grace_s`). Default: none.
- `tasks_dir`: Claude Code's task lists folder, read for each team's milestone list
  (`<tasks_dir>/<product>-milestones/*.json`), not for `task_lists` (loop's functions find their own folder). Default: `~/.claude/tasks`.
- `state_dir`: the folder holding the tools' `savings.jsonl` folders (`tessera`, `cctao`, `ccwuji`). Default: `~/.local/state` for `tessera` and `cctao`; for `ccwuji`, `$XDG_STATE_HOME` when it is set to an absolute path, else `~/.local/state`. A given `state_dir` is the root for all three.

#### What it reads, and what it never writes

It reads the manifests, each team's `team.json`, `v2/state.json`, `v2/messages.db` (read-only; immutable when there is
no `-wal` file), the `HALTED`, `v2/up`, `v2/down` and `v2/heartbeat` markers; transcripts,
subagent folders and status-line logs; each build queue's job files, `queue.toml` and `queue-runner.json`; the warm lock of each session's and running subagent's worktree; the milestone task lists and loop's task-list lines; the savings files; the free space of the volume holding the home folder; the output of `ps`
and of herdr's `pane list` and `agent list`.

It also reads land's record files in each team's land folder (see `landing` under A team row): `queue/*.json`, `reviews/*.json`, `landed.log` and
`v55-published.jsonl`, and each build queue's `<parent>/restart/stages/*.json` stage records for the integration batches
running now, each counted for the team its `team` key names (the stem of that manifest path); a record with no `team` key
counts for every team, as land's `running_batch_wos` and `stage_holders` do, and one whose `team` is not a string for no team (a record whose pid is not in `ps` is left out). It runs none of land's commands or code.

It takes or tests no flock (the queue runner's included) and runs no git command. Alongside `ps`, herdr's two list commands and, through shared's `disk_free_gib`, `osascript` once per pass, it runs at most one `lsof -Fpfn` for the tool pids on each live `ps` run, with a five-second timeout. If `lsof` fails or times out, the `ps` data is still used without its details; the failure is silent and does not trigger `ps` back-off. It builds a team's codeteam2 `Team` only once `<team home>/v2/launch` exists, so
it makes no v2 folder. `collect` itself writes no file. The one file the live deck writes is its error log (`$CODETEAM_DECK_LOG`, else
`~/Library/Logs/codeteam-deck.log`). A relative log path, including a literal `~nosuchuser/deck.log`, resolves against the process's working folder. Its parent folder is created there; a write failure is ignored. A source that fails gives
None, an empty value or `"?"`, so one broken source never stops a refresh.

#### Cadences

Per `Cache`, a source is read again only when its interval has passed:

- state.json: every refresh (parsed only when its size or mtime changed).
- ps: at most every 5 s. `Cache.ps` holds the process collection guard: it starts no new live job while the previous job is running or a surviving child PID remains alive, and backs off for 60 s after a timeout. While a job is in flight or in back-off, the last good process list is reused where available; the snapshot's errors report a running job or back-off. When the wait for a newly submitted job expires, errors include both `ps: no answer in <N> s` and `ps: previous run is still running`. The survivor check uses the time it was recorded to distinguish a reused PID. A job that raises is cleared and reported as `ps: <error>`; a non-timeout failure remains reported on subsequent cadence and in-flight ticks until the next result is taken. A supplied `ps_text` uses a fresh guard. messages.db, each team's milestone list and task-list lines, the build queues and runner states: at most every 5 s.
  Each session's transcript, status-line record and subagents: at most every 5 s.
- Warm locks: every 10 s. Compaction counts and the search of every projects folder for a missing transcript: every 30 s.
- Landing records: at most every 5 s, for each team. The build queues' stage records are read at every refresh.
- Savings: at most every 30 s, for the whole deck.

### The snapshot

`collect` returns this dict, after `model.derive` has added the flags and the alerts.

- `version`: `1`.
- `at`: the `now` the snapshot is as of.
- `took_s`: seconds the call took, rounded to 3 places.
- `errors`: strings, one for each source that failed as a whole: `ps: <error>` and `herdr <session>: <error>`.
- `volume`: `{"free_gb"}`, the free GiB of the volume holding the home folder, as macOS counts it
  (purgeable space included), rounded to 2 places and read once per pass, else None.
- `teams`: team rows, in manifest order (below).
- `builds`: `{"queues", "warms", "procs", "zit_waits"}` (below).
- `alerts`: from `model.derive` (below).
- `savings`: only when a line the deck reads falls in the last seven days (below).

#### A team row

A manifest that loads as a v2 team (its `v2/launch` folder exists) gives:
`name`, `manifest` (the manifest's path), `home`, `root` (the manifest's `worktree_root`, else `~/devlop/<product>-team`),
`state` (`"HALTED"`, `"up"`, `"down"` or `"?"`, from the marker files), `heartbeat_age_s` (None when `v2/heartbeat` is
unreadable), `cap`, `running` (sessions whose herdr status is not `"absent"` or `"?"`), `lanes_running`, `mail_waiting`
(queued plus held, ride-along mail not counted), `broadcasts_waiting`, `msgs_last_hour`, `messages`, `sessions` and, only when
present, `milestones`, `task_lists` and `landing`. `mail_waiting`, `broadcasts_waiting`, `msgs_last_hour` and `messages` are None when the team has no
messages.db.

- `messages`: the messages.db summary without its `recent` list (`queued`, `held`, `broadcasts_waiting` and the `by_target`
  waiting fields leave out ride-along mail; the other counts include it): `hourly` (24 counts, oldest first), `last_hour`, `top_senders`
  and `top_recipients` (up to 5 `[name, count]` of today), `broadcasts_today`, `queued`, `held`, `broadcasts_waiting`,
  `delivered_today`, `last` (the newest 10 `{id, ts, sender, kind, recipient, target, text}`), `by_target` (per target
  `{waiting, held, delivered_today, oldest_waiting_ts, broadcasts, oldest_mail_ts}`) and `max_id`. A waiting broadcast is a queued or held,
  non-ride-along message to `all` in any case.
- `milestones`: the team's `<product>-milestones` task list, a list of `{"id", "subject", "status"}`. `status` is `pending`,
  `in_progress`, `completed` or `?`. Ids that are 1 to 18 ASCII digits come first, ascending as numbers; the rest follow
  by id as text. The key is absent when `[v2] status_lists` is not true (the folder is then not touched), the list's folder is
  missing, or it holds no readable task. A task file that cannot be read or is not a JSON object is skipped.
- `task_lists`: loop's `codeteam2 lists` lines for the team, verbatim from `dan.lists.reports`:
  `{"exceptions": [str], "summary": [str]}`, the lines of `exception_lines(team, now)` and
  `milestone_lines(team, now)` (one line per milestone tag). It is `"?"` when those functions cannot be imported or
  either raises. The key is absent when `[v2] status_lists` is not true (nothing is imported or called) or both lists
  are empty. Read at most every 5 s per team.
- `landing`: `{"review_waiting", "review_oldest_s", "held", "promoted_age_s"}`, from land's records in its land folder.
  `review_waiting` counts the landing-queue entries waiting for review: not held, with no work order in that team's
  running integration batches (the batches whose stage record's pid is in `ps` and whose `team` key names a manifest with the team's stem `<stem>`, or that has no `team` key, taken together), review `"pending"`, and a review record of one of its work orders with a reviewer
  still `"pending"` and a `requested` time (land's "waits: <Name>'s review"). An entry whose "wos" is not a list of strings is damaged: it counts in neither
  `review_waiting` nor `held`, and a review record whose `reviewers` is not a mapping has no pending reviewer. `review_oldest_s` is the seconds since
  the earliest such request, else None. `held` counts the entries with a hold (`true`, or `{by, at, because}`).
  `promoted_age_s` is the seconds since the newest promote in `landed.log` or publish in `v55-published.jsonl`, else
  None. `review_waiting` and `held` are None when `land/queue` cannot be listed. The land folder is the one land
  reads (and `codeteam-land queue`): the manifest's `worktree_root` (with `~` expanded), else `~/devlop/team-<stem>`,
  then `land`. The key is present only when the team row loaded, its manifest can be read, and that folder exists.

A manifest that loads as a v1 team (no `v2/launch` folder) gives: `name`, `manifest`, `home`, `root`, `state` (`"v1"`),
`heartbeat_age_s` (None), `cap` (None), `running` (0), `lanes_running` (0), `mail_waiting` (None), `msgs_last_hour`
(None), `messages` (None), `sessions` (`[]`) and, only when present, `landing`. It has no `broadcasts_waiting`, no `milestones` and no `task_lists`.

A manifest or team that will not load gives an error row: `name` (the manifest's file stem), `manifest`, `state` (`"?"`),
`error` (the message) and `sessions` (`[]`).

#### A session row

In `sessions`, one for each session herdr shows, or that ended within the last hour and has a session id. When herdr does not answer, every session of the team is listed, with `herdr.status` `"?"`:

- `team`, `key`, `name`, `role` (`orc`, `lane`, `designer`, `guard`, `builder` or `assistant`), `agent`, `cwd`, `worktree`
  (the first folder at or above `cwd` that holds a `.git`, else None), `sid`.
- `herdr`: `{"status", "since"}`; `status` is herdr's agent status, `"absent"` or `"?"` (herdr did not answer).
- `transcript_state` (`"ended"`, `"in-turn"` or `"?"`) and `transcript_mtime`.
- `model` and `effort`, and `context` `{used_pct, window, compactions, compactions_partial}`, `cache`
  `{warm, hit_ratio, expires_in_s}`, `cost` `{session_usd, seat_today_usd, seat_today_partial}`: all five are None
  when the session has no status-line record.
- `mail`: `{waiting, held, delivered_today, oldest_waiting_s, broadcasts, oldest_mail_s}` (`waiting`, `held`, `broadcasts` and the oldest ages leave out ride-along mail), None when the team has no messages.db.
- `draft_since`, `prompt_first_seen` (epoch seconds when the loop first saw the permission question in the session's pane; Nos and retries do not restart it; None when there is none), `prompt_since` (the loop's 2-minute No clock, from state.json; None when there is none), `api_error`, `idle_exit_in_s` (None unless herdr shows the session idle or done and the loop will end it).
- `recent`: `{"tools", "trace", "messages"}`: up to 5 `{name, summary}` tool calls, up to 12 tool names, oldest first, and up
  to 5 `{ts, dir, peer, kind, text}` messages (`dir` is `in` or `out`).
- `turns`: up to 12 entries, oldest first, each the turn's output tokens, or `{"compacted": true}` where a compaction fell;
  `turns_left`: about how many turns fit in the context window, or None.
- `agents`: the session's subagents written within 6 hours, each `{id, type, description, depth, parent, finished,
  worktree, started, last_write, last_state, tokens}`. `last_state` is `"ended"`, `"in-turn"` or `"?"` (always `"?"` for a finished
  agent).
- `flags` (added by `model.derive`): `{between_turns, blocked, blocked_for_s, held, permission_prompt,
  permission_prompt_for_s, typing, api_error, waiting_on_finished_child}`. Each agent has `flags` too: `{stalled,
  waiting_on_finished_child, orphan, waiting_on_lock}`. For a live agent silent for `stall_s`, `waiting_on_lock` is the zone name when a matching join has the zone's zit lock file open, else None; it suppresses `stalled` and is shown as an amber `waiting on <zone>` badge. An open lock file does not distinguish the holder from a waiter. `permission_prompt` is true when the row's `prompt_first_seen` or `prompt_since` is set;
  `permission_prompt_for_s` is now − `prompt_first_seen`, else now − `prompt_since` (a record from before the loop wrote `prompt_first_seen`), else None. A session at a permission question shows the prompt
  ahead of blocked, since herdr reports a permission dialog as `blocked`. The team-box row badge is the first that
  applies of: child done, ` prompt <dur>` (amber), blocked, held, typing, api error, mail, exit. The focus box lists,
  in order: child done, `permission prompt <dur>` (amber), blocked, typing, api error, exit.

#### builds

- `queues`: a list, in queue folder order, of `{"label", "unknown", "runner", "classes"}`, one per folder that holds
  a readable job of any state or has a `"live"` runner; a folder that is missing or cannot be listed, or is empty
  (no readable job) with no live runner, is left out. `label` is
  the name of the checkout the folder sits in (`<checkout>/run/queue`); `unknown` counts `*.json` files that are not
  jobs. `runner` is `{state, pid, beat_age_s, budget, used, load, load_max,
  swap, swap_max, load_hold, swap_hold}` plus `teams` (per team `{running, waiting}`) when a live runner's file has a
  `teams` object; `state` is `"none"`, `"?"`, `"stale"` or `"live"`, and only a live runner has its numbers and holds (a stale runner keeps its `pid` and `beat_age_s`). `classes` is
  four entries in the order `full`, `post`, `pre`, `dev`, each `{class, guaranteed, ceiling, held, running, queued,
  waits, broken}`: `held` counts queued jobs held for `warm`, `load` and `swap`; `running` and `queued` are job dicts
  (`ticket`, `class`, `key`, `worktree`, `team`, `session`, `submitted`, `started`, `finished`, `pid`, `state`, `cost`,
  `estimated_start`, `kind`, `position`, `hold`), with `running_s` and `pid_alive` added to a running job and
  `waiting_s` to a queued one; `waits` is `{n, median_s, max_s, window_h}`; `broken` counts broken jobs in the window.
- `warms`: the warms in progress, each `{state: "held", pid, team, session, worktree, tool, since, elapsed_s}`, or
  `{state: "?", worktree}` for a lock found while `ps` did not answer, so its holder cannot be checked (an unreadable holder
  while `ps` answers gives no warm).
- `procs`: worktree path -> pids of matching tool processes; None when `ps` did not answer, so no agent is called stalled. A process matches when its cwd is the worktree or a descendant, or its arguments name the whole worktree path, and its arguments contain a whole tool name: `swift-frontend`, `swift-build`, `swiftc`, `cargo`, `rustc`, `make`, `xctest`, `swift-test`, `xcodebuild`, `ccjin`, `ccwuji`, `ccting`, `cctao`, `codeteam-land`, `git` or `pytest`.
- `zit_waits`: worktree path -> zone name for a matching `codeteam-land join` process with a `codeteam-zit-<zone>.lock` file open, with the zone URL-decoded; None when `ps` did not answer. This reports the open file, not verified lock ownership or contention.

#### alerts (added by `model.derive`)

A list, newest `since` first, of every condition that holds now: `{key, kind, team, session, text, since}`. `kind` is
`disk_low`, `heartbeat`, `over_cap`, `blocked`, `held`, `child_finished` or `stalled`.

#### savings

A list of 7 `{"day", "teams"}` entries, today first (`day` is an ISO date in the deck machine's local time zone). Each team
entry is `{"team", "total", "tools"}`: `total` is the team's saving that day, `tools` maps `ts`, `cctao` and `ccwuji` to that
tool's saving, only for tools with a line that day. Teams are in name order with `other` last; a day with no line
has `teams` `[]`. The key is absent when no line the deck reads falls in the seven days.

Each tool appends one line per answer to `<state_dir>/<folder>/savings.jsonl`: `ts` is tessera, `cctao` cctao and `ccwuji`
ccwuji. A line is one JSON object with the keys `time`, `folder`, `verb`, `output_tokens`, `baseline_tokens` and `session` (the `CODETEAM_SESSION` value of the agent session that called, a non-empty string).

- The deck reads `time`, `folder`, `output_tokens`, `baseline_tokens` and `session`; other keys are ignored. A line is skipped
  when it is not a JSON object, lacks one of those five, has a `session` that is not a non-empty string, has a `time` the deck does not read (next bullet), has a token
  value that is not a whole JSON number (`1500.0` is bad, and so is a bool), or has a `folder` that is not an absolute
  path. Lines written before the tools recorded `session` are therefore left out of every total. A missing or unreadable file gives no lines.
- The deck reads a `time` that is an RFC 3339 time in UTC: `YYYY-MM-DD`, then `T`, `t` or a space, then `HH:MM:SS`, an
  optional `.` and a fraction of any number of ASCII digits (truncated to microseconds, never rounded up), and the
  offset `Z`, `z` or `+00:00`. Second `:60` at 23:59 on any date is read as a leap second on that UTC day (23:59:59 plus
  the fraction); `:60` at any other minute is bad. The epoch is a float: it keeps the UTC day for 1425-08-04 to
  2514-05-29 (and the exact microsecond for 1697-10-17 to 2242-03-15), which covers the seven days the deck shows;
  outside that a `.999999` time can round into the next second, and at 23:59:59 into the next day.
- A line's saving is `baseline_tokens - output_tokens`, as written; a negative one is not clamped.
- A line is placed under the team whose root holds its folder (the folder, or a folder above it, by whole path parts;
  `.` and `..` are resolved by their text, symlinks are not followed, no file system call is made). The deepest root wins;
  of equal roots, the manifest whose file name sorts first. A line under no root is `other`. The roots are those of
  every manifest the deck reads, not only the teams `names` shows; a manifest that fails to load counts for nothing, so
  its lines go to the next team whose root holds them, else to `other`.
- A line whose `time` has no local date is skipped.
- Files are read whole, never written, truncated or locked.

#### Files

In `lib/dan/deck/`, `collect/snapshot.py` builds the snapshot and `collect/cache.py` defines `Cache`.
`model/derive.py` defines `THRESHOLDS` and combines session flags, agent flags and alerts. The render and
motion packages share `model/row.py`. The program uses `enabled.py` to decide whether to animate.
`v2/codeteam2/deck_app.py` parses the command and starts the terminal deck in `live.py` or the web
server in `v2/codeteam2/deck_serve.py`. Both use `server/_refresh.py` and `server/log_error.py` for updates
and error handling.

`read_savings.py`,
`savings_teams.py`, `savings_team.py` and `savings_by_day.py` build `savings`; `team_milestones.py` and
`read_task_list.py` build `milestones`; `team_task_lists.py` builds `task_lists`; `milestones_panel_rows.py` lays out both for the panel.
`collect/add_landing.py` (with `collect/read_landing.py`, `collect/read_running_batch.py` and `collect/landing_summary.py`) builds `landing`; `render/_landing_line.py` and `web/js/landingLine.js` show it.
