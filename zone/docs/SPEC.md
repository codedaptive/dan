# SPEC

What this zone must do. Changes come from the user and the repo-orchestrator.

## The build queue (settled S-16, REQUEST #1189)

- Every test run (`make zone-test`, `make zone-test-one`) and every gated build (`swift`, `cargo`, `xcodebuild`) goes
  through one runner, `bin/codeteam-buildq`, which shares a CPU budget between five classes (`land`, `full`, `post`, `pre`,
  `dev`): each has a guaranteed share and may borrow what is idle up to its ceiling, round-robin by team inside a class.
  Ahead of the classes, a team with work waiting and nothing running starts one job, over the budget if need be (Bob,
  2026-11-17); an idle team keeps nothing back. The runner's heartbeat shows each team's running and waiting count.
  No load guard: load never holds a start (R-16). The swap guard holds dev starts when swap use exceeds `swap_max`
  (90% by default).
- A job is a file. A test run's submitter gets a ticket at once and waits in bounded steps (`zone-tool job submit`,
  `job wait`, `job status`), so a shell command can stop waiting while the job remains queued or running; killing the
  shell does not stop a run started by the runner. A gated build through `codeteam-slot` is a job file too, but it waits for its turn inside the caller's
  shell and then runs as that shell's child, as before the queue.
- The runner can die and come back at any time and settle every job from the files; no job runs twice.
- The queue never fails a build: when it is unavailable (any fault, no runner, or a hung runner), the build or test runs
  where it was asked, and says so. Exception: when the runner is not responding and a job is already running in the same
  worktree and port, a job submitted with --wait waits for it, up to --wait, and then runs where asked (exit 4, still queued, if --wait runs out first); without --wait it stays queued
  for the runner and says so (moot fact 23be531d, `codeteam-jj build queue fallback beside a running job`, Orc-Codeteam-jj
  2026-11-22). The fallback scans the queue outside its lock, so a job submitted after that scan and started by
  the runner before the lock is not seen: the fallback can start beside it, and both run in that worktree and port
  until one ends. The window for such a start is about one scan (~3 s), the mirror of the runner's own gap
  (Orc #13947). The live-queue runner starts through launchd outside the client's process tree,
  so killing a build's process tree cannot kill it.
- A repeat on unchanged code (the folder's files) is answered from its record without queueing.
- A type-check that could not run (its command exited 5, such as a full build queue or a cctao that could not start) is
  never reported as a code failure: zone-tool keeps no check result and exits 7 (COULD_NOT_RUN), from `job submit` and
  `zone-tool check` alike; 5 stays REFUSED.
- Interface: "Interface: what other zones may rely on" below. How the queue works: `build-queue.md`. Its decisions are 134-160 in
  `v2/DECISIONS.md`, and its acceptance results are in `v2/RESULTS.md` (Bob's orders #1243, point 3).

## Zone moves after a publish

- A zone whose move onto base failed stays listed for retry and is moved again at each
  queue-run pass that gets past its restart and position checks, until it moves. The orchestrator hears of a failure
  when the record does not already hold that same failure for the zone, so a repeat on the next pass is silent.

## Interface: what other zones may rely on

What each call guarantees, what it refuses, and what other zones may rely on.

### Shared path and mirror helpers

`dan.paths.expand_home_or_literal(path, home, named_user)` returns a path containing NUL unchanged. Otherwise it returns `expand_home(path, home, named_user)`, or the original path if expansion raises `ValueError`.

`dan.model.mirror_enabled(remote)` returns `str(remote or "") != "none"`. It is the shared predicate for the mirror remote setting; an unset, empty, whitespace-only or padded `" none "` value leaves the mirror on. `dan.manifest.mirror_on(manifest, save_push=False)` additionally returns false when `save_push` or `local_only` is true, otherwise it returns that predicate's result for `mirror_remote`. `backup_remote` reads only which remote (ADR 0291). `mirror_min <= 0` stops only the scheduled push, not the mirror, so `mirror_on` does not read it. With a configured manifest, the loop retains its hourly branch sweep when the scheduled push is disabled. `dan.model.patrol_text(heads_remote, mirror_on=False, mirror_min=60)` includes the backup-mirror clause only when `mirror_on` is true, naming the supplied interval: `hourly` at 60, `every <n> minutes` otherwise, `no scheduled push` at zero or below; callers must supply the effective mirror state to include it. The loop's patrol passes the team's `mirror_min` and the effective mirror state for its ride-along text, and its branch audit passes that state to `branch_lines`. The runtime branch audit uses the same effective mirror state to decide whether local heads are the match when backups are off.

`BranchLeftovers` holds local, remote and unmirrored branch lists and a `held` list defaulting to empty. `branch_lines` renders held finished work-order backup refs as one informational `HELD ON PURPOSE (branches)` line, with up to six refs. When the mirror is enabled the line names it; when disabled it omits the mirror location and suppresses the ordinary backup-leftovers line. The optional `mirror_on` argument selects the mirror state; if omitted, the shared `mirror_enabled` predicate determines it from `mirror_remote`. `SessionLedger.branch_leftovers` takes held refs from the runtime result's ninth element when present, otherwise an empty list; this adapter support does not by itself guarantee the runtime patrol carries that list through. `FakeLedger.branch_leftovers` returns its `held_branches` as the held list.

`dan.ports.ps_table.ps_table(proc, survivor=None)` bounds its process-table `ps` call to `PS_TIMEOUT_S` (10 seconds) through the process runner, which kills the process group and attempts to reap it on timeout. With a survivor guard, a live recorded survivor prevents a new `ps` and raises `ProcessError` naming its pid; if the process runner raises `ProcessError` with a pid, the guard saves that pid before the error propagates. `ProcAdapter.descendants` and `ancestors` propagate a process-table failure; `ppid` returns `None`.

`PsSurvivor(proc, files, clock, path)` stores a pid and `clock.now()` as `started` in an atomic JSON record. `live_pid()` returns the pid only when the record has an integer pid and a finite float start time and `pid_alive(pid, started=started)` is true. It tries to remove malformed or dead records; a file read error returns `None` without removing the record. File errors during removal and save are suppressed. `ProcAdapter` enables this guard only when its `files`, `clock` and `home` arguments are all supplied, using `state_root(home)/ps-survivor.json`. The local Git and Wuji workflow builders supply them.

When `ProcAdapter.kill_tree` cannot read descendants because of `ProcessError`, it writes one stderr line naming the root pid and error, signals only the root with the requested signal, and returns; an already-gone root is not an error. Invalid pids are rejected first.

### Build queue lock fault reporting

`ZoneRules.queue_lock(ports, q, ticket=None)` bounds a take of `Q/.lock` by `CODETEAM_BUILDQ_LOCK_WAIT`. On timeout it raises `LockStall` without running the body; an OS error raises `LockStall` with that error as its cause. The lock operation writes no fault line. A caller that catches the stall reports its own give-up with `ports.rules.lock_wait_fault(ports, error, tool="zone-tool", purpose=..., outcome=...)`. The writer accepts an optional reason, a keyword-only job and a keyword-only tool, defaulting to the slot tool; it uses the job's worktree for the fault folder when a job is supplied, otherwise the caller's folder. It distinguishes a failed take from a timed-out wait and writes `lock-wait: <failure> to <purpose> (ticket <t>); <outcome>`, omitting the ticket clause when no ticket was supplied. Deduplication uses the whole line, so different tickets are distinct. It suppresses an OS error writing the fault log.

### Lane edit rules in `dan.paths.walls`

The one rule for "what may this lane edit", with one exception, SPEC v5.5 §18 item 2: a generated file the lane's v5.5
request may carry (see the `refused_by` bullet). `share/claude-hooks/zone-guard.py` uses it for every edit by a zoned or walled
lane (an unwalled `.` lane is checked only for orchestrator-owned paths, see the guard paragraph below).
`codeteam push-up` uses it too (`walls_refusals` in `bin/land_v55/session/doors/walls_refusals.py`, ruling R-3), listing each refused path with its
owner; push-up takes no generated-file exception, so it lists such a file as refused.
With `<CODETEAM_HOME>/lib` on `sys.path`, import `Walls`, `refused_by` and `generated_crossing` from
`dan.paths.walls`. The program binding `dan.program.walls.load_walls` supplies local file readers to
`dan.hooks.zone_guard.ownership.load_walls`. Importing the rules reads no environment or files.
For a team whose manifest sets `[land] jin = 2`, the zone guard also refuses an Edit, Write, MultiEdit or NotebookEdit under `validation/jin/` (matched case-folded): only ccjin writes receipts there. A Bash run of ccjin is not refused.

For Codex `apply_patch`, the guard extracts file paths from add, update, delete and move-destination headers, including indented headers, and applies the walls to each path. The parser trims surrounding whitespace, skips empty paths and keeps each path once in first-seen order.

The zone guard adds one more exception, which push-up does not take: the team's `team/guard-allow.toml`, read anew on every call (Bob #13922).
Its tables are `["*"]` (every lane) and `[<lane>]`, each with `write = [...]` and `run = [...]`: absolute or `~` paths
outside the repository, where a listed folder covers what is under it. An entry inside any worktree of the repository is
ignored (walls come only from the manifest's `owns`, Orc #14213).

- `Walls(lane, zone, owns, lanes, zone_docs, orchestrator_owns=())`: a frozen dataclass of one lane's facts. `lanes` is team.json's
  `"lanes"` as is (an entry may lack `owns` or `path`; one that is not a dict is skipped); `zone_docs` is
  `zone/zone-docs.json` (keys starting `_` are comments); `orchestrator_owns` (a tuple, the last field, default `()`, so an existing
  `Walls(...)` construction keeps working) is the manifest's list of paths the orchestrator owns (settled S-8); the manifest's top-level `charter` key (read by `lib/dan/hooks/zone_guard/charter.py`, not a `Walls` field) is a file path whose text `mode_start.py` shows again to the orchestrator and the designer on a compact start, and unset, empty, unreadable or missing prints nothing; the top-level key `workshop_files` (also not a `Walls` field) is read by `lib/dan/hooks/zone_guard/workshop_refusal.py`: every session is refused a write to a path under one of its entries, whatever `orchestrator_owns` or `lane_shared` say, except the designer's session and its subagents (`CODETEAM_SESSION` names an `[[assistants]]` entry with role `designer` and there is no `CODETEAM_SWT`); with the key unset, nothing is refused. Methods: `others()` is `[(lane, path or glob)]` that
  other lanes own (their zone folder, unless it is `""` or `"."`, and their `owns`); `walled()` is true for a
  whole-repo lane (zone `"."`) when `others()` is not empty; `orchestrator_owned(rel)` is true when `rel` matches an entry of
  `orchestrator_owns` the way `owns` matches (the folder and what is under it, an exact file, or a glob), or matches one with
  case folded on both sides. An entry holding `*`, `?` or `[` is a glob for every reader (the zone guard,
  `owned_glob_matches` and land's folder paths alike), whether or not a path of that literal name exists in the
  tree: `[...]` is a character class and `[!...]` its negation, which live entries such as `zone/docs/[!b]*` rely
  on. A path whose name holds a bracket is written with the bracket escaped as a class of one, `app/[[]slug]` for
  the folder `app/[slug]` (vmnkkuot#118; ADR 0272); `in_area(rel)`; `in_g1_zone(rel)` is true when `rel` is in the lane's zone as land's G1 builds it (`Team._zones`) and matches it (`touches_zone`): a `.` lane with `owns` has exactly its `owns`, a `.` lane without `owns` the whole repo, any other lane its zone folder and its `owns`; it does not apply `orchestrator_owns` or `refused_by`, callers ask those; `owns_doc(rel)`; `lockfile(rel)` is true when `rel`'s file name is in `LOCKFILES`
  and `orchestrator_owned(rel)` is false: a lock file every lane may edit, anywhere. `refused_by` and the landing tool's
  wall check (`check_work_order`, `bin/land_v55/core/queue/check_work_order.py`) both ask it (R-3, D540). That wall check
  also lets through a generated file outside the zone whose input the same change edits, unless `orchestrator_owns` names it,
  and a ccjin receipt under `validation/jin/<check>/` that ccjin accepts for a declared check (its signature holds and its
  file name is its id), the tests list such a receipt names, or a receipt the request removes while the tree holds an
  accepted one for that check; any other file under `validation/jin/` or `.jin/` stays outside the walls
  (`g1_outside_walls`, `jin_receipts_passing`, SPEC v5.5 §18 step 3). For a member of a landing set, its own
  files leave out each commit on another member's own first-parent chain that is not on its own (`work_order_files`,
  `bin/land_v55/core/queue/work_order_files.py`), since that member's check walls them; a merge commit of its own that carries edits of its own (an edit made while
  merging a partner) stays its own, with those files (`own_commits`, `bin/land_v55/core/review/own_commits.py`). A
  merge carries own edits when some file in it differs from that file in each parent and, for a two-parent merge, its
  tree differs from the clean `git merge-tree` result of its parents or the parents conflict; a tree that is the
  parents' clean auto-merge carries none. An octopus merge has no such test: any file that differs from every
  parent counts. A member that fast-forwards onto
  a partner's tip has the partner's commits on its own first-parent chain, so they stay its own and it is refused for
  the partner's files outside its zone, as a lone work order would be: merge partners with `--no-ff`. On a v5.5
  team a partner merge is one that ccwuji makes for a named set or a `--with` cut (SPEC v5.5 §17 step 2). A member's
  own `--no-ff` merge of a partner, which nothing names, is not a partner merge. Tool-check refuses it, as it refuses
  any unnamed merge that no record base heads (land #43309, Kong; ADR 0182).
  On a ccwuji team the plan check takes a request's own commits from `HEAD --not zone/<zone> <base>`: those that
  carry its `Worktree: req/<zone>/rwt-<wo>` trailer (the provenance hook writes it on each commit before the join) or
  its `Wuji-Request: rwt-<wo>` trailer (written at the join), so a held or moved partner's commits never count as
  its files. A commit ahead of the zone that carries neither, beside commits that do, is judged as the request's own:
  it can only have come from around the provenance hook, and skipping it would let its files through unchecked. A
  request ahead of its zone with no trailered commit at all exits 2 naming the commits; with none ahead it has no files
  (runtime df354b8c1 and 177cf79d4; Orc-Dan #37622, #37994, #38510; ADR 0170).
- `load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None) -> Walls`: strips whitespace and `/` from `zone` and
  each `owns` entry (empties dropped), reads `team_json` (a path, or `None`) for the lanes and
  `<codeteam_home>/zone/zone-docs.json`. A team.json that is missing, unreadable, not JSON or without a `"lanes"`
  object gives `{lane: {"path": zone}}` (no other lane's area); a missing, unreadable or non-object zone-docs.json gives `{}`. Call it
  explicitly; nothing runs at import. `manifest` (a path, or `None`) is the team's manifest TOML (`teams/<team>.toml`,
  the path in `CODETEAM_MANIFEST`); it is read with `tomllib`, only inside `load_walls`, for the top-level list
  `orchestrator_owns` (settled S-8), whose entries get the same strip as `owns` (whitespace and `/`, empties
  dropped). `None`, a missing or unreadable file (a folder too), bad TOML, an absent key, or a value that is not a
  list gives `()`: a team whose manifest does not set the key changes nothing. A top-level key must come before the
  first `[[lanes]]` table, or TOML puts it inside that table and it is not seen.
- `refused_by(rel, walls) -> str | None`: `rel` is repo-relative, as git records it. First rule, ahead of every other
  (lockfiles, the lane's own area and `owns`, its own SPEC and INTERFACE, S-7): when `walls.orchestrator_owned(rel)` is
  true it returns `ORCHESTRATOR`, for every lane (zoned, walled or an unwalled `.` lane).
  Otherwise `None` means the lane may edit it: a lockfile anywhere (`Cargo.lock`, `Package.resolved`), a path in `walls.in_area`, or the lane's own SPEC and
  INTERFACE (`walls.owns_doc`). One exception to `in_area` (settled S-7): for a walled lane, `refused_by` does not
  take `in_area`'s word for a file in `docs/reference`, `docs/_public/reference` or `docs/internal/reference` named for another lane, or listed in
  `zone_docs` for another zone; it returns that doc's owner, as below (`in_area` itself still says True). Zoned lanes
  and an unwalled `.` lane are unchanged. Otherwise it returns the owner, so push-up can
  list each refused path with its owner: for a file in one of those three folders whose name `zone_docs` lists, the lane whose
  zone `zone_docs` names (`ORCHESTRATOR` when no lane has that zone); for one carrying a lane's zone name, that
  lane; else the first lane in team.json order whose area (zone folder and `owns`) matches,
  else the same match with case folded, else `ORCHESTRATOR` (no lane owns it). A walled lane is never its own
  owner. The guard needs only `None` against not `None`.
  One exception, in the guard and not in `refused_by` (SPEC v5.5 §18 item 2,
  `lib/dan/hooks/zone_guard/generated_write.py`): a write (the Write and Edit tools, or a shell write) the walls
  refuse still goes through when the path is in one of the lane's v5.5 request folders (`<team>/wo/<lane>/<name>`;
  a Wuji request folder of this lane (`wuji_request`,
  `lib/dan/hooks/zone_guard/wuji_request.py`; its record is `wuji-folder.json` in the worktree's git dir)), the
  manifest's `[land] generated` table is not
  empty, `generated_crossing` (`lib/dan/paths/walls.py`) lets the path cross given the request's changed paths
  plus the path. The changed paths: git's working tree against the
  base, the newer of the merge-base with `refs/heads/zone/<lane>` and, when the Wuji record has a `base` key, the
  merge-base with it, which must be a lowercase 40-hex commit id, else it refuses; with no `base` key, the zone merge-base
  alone; plus untracked files. An unreadable record or one that is not a JSON object,
  a git failure, a merge commit between the base and HEAD, or two merge-bases not in line
  refuses. A zone ref moved back never takes the base below the merge-base with the record's `base`; a
  record with no `base` key reads the zone merge-base alone; a `base` that is not a lowercase 40-hex commit id, or names no
  commit, refuses. The guard reads only `wuji-folder.json`; a folder holding only `mortar-folder.json` is refused.
  Wuji's join and resolve rewrite that `base` when they replay a request whose record names
  partners; its join of a request with no partners, and a plain rebase, leave it as it was, so after either a zone ref
  moved back makes the zone commits above the old `base` count as the request's own.
  `git add`, `git rm` and `git mv` of such a path stay refused; shell commands that write, move or delete it are judged like
  the Write and Edit tools. Because a regenerator may replace a file by `mv` or remove it first (Orc #10273), shell `rm`, `unlink`
  and `mv` count as writes under §18 item 2: the guard lets them through only for generated globs whose inputs the request
  changes, and G1 (§18 item 3) checks the same rule at landing.
- Constants: `ORCHESTRATOR` (`"orchestrator"`), `LOCKFILES`, `OWNED_DOC_DIRS`
  (`("docs/reference", "docs/_public/reference", "docs/internal/reference")`): the folders where a zone's SPEC and
  INTERFACE and their copies live, named for the zone.

The guard (`share/claude-hooks/zone_guard/lane_rule.py`) builds its `Walls` through `load_walls` and passes `manifest=manifest()`, which is
`CODETEAM_MANIFEST` when set (zone-tool reads a leading `~` as HOME; both launchers export it), else `<codeteam home>/teams/<team>.toml`. Its `holds_zone`
(staging a folder that holds the zone or its docs is fine only when the folder is in one of the lane's own copies) treats `docs`, each `OWNED_DOC_DIRS` folder and their
parents (`docs/_public`, `docs/internal`) alike.

The lane's own copies, as the guard knows them, are its standing worktree folder (`workcrews/<lane>/`),
`wo/<lane>/<name>` request trees and `zwt/<lane>` (the v5.5 zone folder), including trees inside those copies. Another lane's `workcrews/<lane>/repo-<lane>`, `zwt/` or `wo/` folder, an unrelated `.claude/worktrees/` tree, a look-alike (`zwt/<lane>X`) and a file directly in `zwt/` are outside. A write to another lane's worktree is refused naming that lane.
A lane session's `ccwuji` command is judged by `check_ccwuji`.
Every codeteam session's guard refuses ccwuji's `land`, `publish` and `publish-hotfix` (`check_ccwuji_landing.py`), with a line naming `codeteam-land`, unless the session is the integrator's own (`integrator_session.py`: the manifest assistant whose agent is `integration-builder`) or the command holds a help flag (`--help`, `-h`, `--version`); the integrator's subagents are refused (SPEC v5.5 §11).
The agent verbs are `status`, `save`, `resolve` and `absorb`, in the lane's own folders only (`resolve` and `absorb` in a
request folder). `--actor` is refused on a verb that writes (`save`, `absorb`, `resolve`); a read (`status`, `log`,
`stats`, `help`, and a help flag `--help`, `-h`, `--version`) takes any flag, `--actor` included; `log`, `stats`, `help`
and the help flags pass anywhere. Every other verb is refused to agents, an unknown one included, `join`, `need`, `undo`
and `snapshot` among them, and runs through the seat's commands (`codeteam-land`) and the hooks (SPEC v5.5 §11 "What an
agent runs"). Refusals print with the CCWUJI: route. Not judged: ccwuji inside another command's arguments, and git's
hooks running `ccwuji guard-hook`.

Stop and SubagentStop: for a lane session (or subagent) whose working folder lies in one of the lane's Wuji request or
attempt folders (`.git` names a git dir whose `wuji-folder.json` has that kind and the lane as zone), each hook first starts
`<ccwuji> snapshot --actor codeteam-zone-guard` in that folder. It runs detached and is never waited for. `<ccwuji>` is
`CODETEAM_CCWUJI`, else `ccwuji` on PATH. A non-zero exit is logged to `~/.claude/audit/hook-events.log` as
`result=ccwuji_snapshot_failed`. Zone folders are skipped, since Wuji refuses a snapshot there. The session's Stop hook
(zone-guard.py stop) runs it from the session's cwd. The SubagentStop hook (zone-guard.py subagent-stop) runs it for a
subagent, from the cwd of the last record in agent_transcript_path, since the hook input's cwd is the parent session's.
Both are detached and print nothing.

For an unwalled whole-repo lane (zone `"."`, no other lane's area in team.json) the pretool hook runs in full when the
manifest's top-level `orchestrator_owns` is non-empty, and for that lane it refuses two kinds of change to a path
`walls.orchestrator_owned` matches, inside the lane's own worktrees under `~/devlop` or `~/dev_docs` (the folders the guard guards for every lane).
The first is a write: Edit, Write, MultiEdit, NotebookEdit, and the shell writes the guard parses (redirects, `tee`, `sed`
or `perl -i`, `cp`, `mv`, `rsync`, `install`, `ln`, `link`, `ditto`, `rm`, `rmdir`, `touch`, `truncate`, `unlink`, `patch`, which judges each file its diffs write or delete: the `---`, `+++`, `***` and `Index:` names, taken as written, cut by `-p` and put under `-d`, `git apply`, which judges the same for its `---`, `+++`, `diff --git`, rename and `copy to` names, quoted ones unquoted, cut by `-p` (rename and copy names by one fewer, none under `-p0`) and put under `--directory`, from the folder `-C` gives; for `sudo -e`, `sudo --edit` and `sudoedit`, each file they name). `patch` refuses a diff whose `---`, `+++`, `***` or `Index:` name holds a raw NUL byte, and `git apply` one whose `---`, `+++`, `diff --git`, rename or `copy to` name holds one, raw or as `\000` in a quoted name (a `copy from` name, which git only reads, is not judged), naming the diff file. The words of `awk`, `gawk`, `mawk` and `nawk` are read as awk, not as a shell line: the `>`, `>>`, `|` and `|&` target of a `print` or `printf`, each `system()` call and each `| getline` command is judged as the write or shell line it is, and is refused unless it is one string literal; the code-loading options `-i`, `-l`, `--include`, `--load` and their `-W` forms, and `@load` and `@include`, are refused. A `getline < file` is not judged, and neither is a program file (`-f`, `--file`, `-E`, `--exec`). A shell write target is read as zsh (the Bash tool's shell) would: each word its braces expand to, HOME and CODETEAM_* expanded, a glob read as the files it matches (a recursive `**` reads at most 10000 folders and gives at most 1000 matches, symlinked and hidden folders not followed). In a lane session a target the guard cannot fully expand is refused: an unresolved `$`, a backtick, braces past the limit, a glob with no match, a `**` past either cap, a glob that could name the allow list or a folder above it, or a relative path whose folder is unknown (after a `cd` it cannot follow, a `cd` of several dirs, or under `sudo -i` or `sudo -R`) (Orc #15471, #15525). So is a `$` target that ends in guard-allow.toml. `ln` without `-s`, `cp -l` and `link` also judge their sources. A word whose braces expand is also judged read with its braces kept (the guard cannot tell a quoted `'{a,b}'` from an unquoted one), as a destination of `cp`, `mv`, `rsync`, `install`, `ln`, `ditto` and `link`, and as a source where the command writes its sources (`mv`, `ln` without `-s`, `cp -l`, `link`); a glob in that reading that matches nothing is not refused. A one-path `ln SRC` is judged as the write of `./basename(SRC)` in the folder it runs from. A copy into a folder above the allow list is judged by each landing name; `ditto` is judged at the folder. Tool paths and diff names are judged as written. `git apply` or `git am` in a folder the guard cannot place is refused; run it from a literal folder. A `git apply` with a `-C` holding `$` is also refused. The
second is `git add`, `git rm` and `git mv` (for `git mv`, the source and the destination are both judged). The housekeeping exceptions of any lane (classify's "own" rules, listed under
"Not in it" below) apply to both. For those git commands the guard reads colon-magic pathspecs, treats a glob at its literal folder prefix, and judges folders that hold orchestrator-owned paths. Exclude pathspecs are not writes; an exclude-only `git add` or `git rm` is judged against the whole tree. A pathless `git add -A` or `git add -u` is also judged against the whole tree. A pathspec containing `$`, or a pathspec-list file option on `git add` or `git rm`, is refused. A git error in these checks refuses the command. Relative paths after a `cd $VAR` or under `sudo -i` or `sudo -R` have an unknown folder unless git's `-C` names one without `$`. `git restore`, `git checkout`, `git commit`, `git push` and other subcommands are not checked
for that lane, and the R-1 scratch-clone refusal does not apply to it. Push-up's walls check still refuses a push that
changes such a path. Nothing else is refused for that lane but `du` and `df`, the package-manager cases, ccwuji's landing verbs, the ccjin receipt refusal (an Edit, Write, MultiEdit or NotebookEdit under `validation/jin/` of a team whose manifest sets `[land] jin = 2`), the workshop-file refusal (a write, `git add`, `git rm` or `git mv` of a path under the manifest's `workshop_files`) and the unreadable-input refusal below: no zone fence, no test-route, make or build refusal. The
write and git refusal names the orchestrator (the manifest's `orc_name` when set, else `Orc-<Product>`) and the manifest's `orchestrator_owns`. Without the key, or with it empty, the pretool hook judges for such a lane only a Bash command's package managers, `du` and `df`, ccwuji's landing verbs, and a command whose check raises a ValueError or RecursionError (below), and the ccjin receipt refusal and the workshop-file refusal on the four edit tools; other tools pass.
The package-manager cases (`check_package_manager.py`): a global install (`-g` or `--global` with any value but false, short flags run together carrying `g`, `--location global`, yarn's `global`, `npm_config_global`, `npm_config_location=global`); a project root that cannot be known, is not found or is outside the walls (the start folder can come from `--dir`, `-C`, `--prefix` or `--cwd`; an `npm_config_prefix` in the command's environment does not move it, but the root found from it is judged as well, so it can only add a refusal); a workspace file (`pnpm-workspace.yaml`, or `package.json` with `workspaces`, or one that cannot be read, is too deeply nested to parse, or is not a JSON object) in a folder above the root that is outside the walls (`outside_workspace_file.py`); a `--workspace`, `-w`, `--filter` or `-F` target naming a folder outside the walls, or one unknown (`$`/backtick); `corepack enable` without an `--install-directory` inside the walls. Zoned and walled lanes are refused the same cases. A manager behind a wrapper the guard does not read, such as `xargs` or `su -c`, is not seen.
In both the full check and the package-managers-only one, a ValueError or RecursionError that escapes a check (a path or command word holding a NUL byte, say, or a command nested too deep) refuses the call: the guard cannot read the input (`unreadable_input.py`). A command line the tokenizer cannot read (an unclosed quote, or a `$'...'` holding an escaped quote) is refused outside the package-managers-only check (with a hint to drop the comment when it holds a `#` that may start one), after its substitutions are judged; in the package-managers-only check its substitutions are judged and the rest of the line passes. A substitution there that the guard cannot read passes with the rest of the line, whatever it names: a documented limit, since only a line built on purpose hides a command that way (hooks #51080, tptsnkur#123; ADR 0253). The same holds for a folder the guard cannot place: an `env -C` or `sudo -D` folder ahead of a `$( )` command that is a quoted `~` or a `~+`, `~-` or `~N` (`unread_tilde.py`). A lane is refused the line. Every other seat (Kong, the docs and docs-review seats, the integrator, the designer and the orchestrator) leaves the folder unplaced, a documented limit beside `cd $VAR`, and judges the rest of the line by its own checks (`unknown_folder.py`; hooks #51800 and #52001; ADR 0253 amendment 1). Pretool's stdin JSON nested too deep to parse refuses the call (`the guard cannot read the input`); other hook events let it run. A line whose command substitutions (counting eval, `bash -c`, `env -C`/`-S` and `sudo -s` inner commands, each under every folder its line runs in) would be judged more than 1024 times is refused (`the guard cannot judge this many command substitutions`; `judge_substitutions.py`). The harness guard refuses the same two inputs (`harness_guard/main.py`, `inner_target.py`), with a limit of 256 judgements.
The orchestrator's own session (`CODETEAM_SESSION` `orc`, no `CODETEAM_SWT`, `CODETEAM_MANIFEST` set) is checked
differently: its writes, `git rm` and `git mv`, and the git forms that rewrite the worktree are refused only in or on a
code package folder, naming the lane whose area covers it or saying it has none (D587, `orc_package_refusal.py`);
the package-manager cases above and ccwuji's landing verbs are refused too, "inside the walls" meaning a folder under `~/devlop` or `~/dev_docs` that is in a git
worktree; `orchestrator_owns` is not read for it, and `git add` is not judged, except that a path under `workshop_files` is refused to it by `git add` (and `git rm` and `git mv`) as by a write. In pretool, a designer's or Kong's session gets the package-manager cases, `du` and `df`, ccwuji's landing verbs, the ccjin receipt refusal and, on the four edit tools, the workshop-file refusal (the designer's session is not refused it). The read-only seats (`spec-guard`, `docs`, `docs-review`) also get git config pointer and include refusals. For these seats a non-builtin git subcommand after a folder the guard cannot place is refused; a builtin is judged as before. When the guard compares an alias set on the same line with the config of the folder where it runs and finds different values, it refuses the command. A git config write outside the clone is refused on every seat. A zoned or walled lane's git command with a config pointer or include on the line or in an expanded alias is refused, including a builtin; the refusal names the source.

In a request folder, a destructive operation (`rm`, `rmdir`, `unlink` or `git rm`) on a folder is refused for a seat covered by the docs-files rule when the folder holds, at any depth, a file whose name starts with a protected prefix in any case: `SPEC` or `INTERFACE`, or only `INTERFACE` for the docs seat. An exact-case prefix is protected even when followed by an underscore; for other-case matches an underscore immediately after the prefix exempts the name. A folder whose candidate matches exceed the guard's read limit is also refused.

### Hook guard follow-ups

- On zoned, walled and orchestrator-only lanes and the orchestrator seat, git command-line includes and includes in expanded aliases are refused even for builtins and commands without stdin. The designer is likewise refused command-line includes; when an alias or config key needed for the check cannot be read, the affected designer, orchestrator or packages-only lane command is refused rather than treated as safe. The guard judges ssh commands from git settings and aliases, including trailing alias arguments, only resolving a folder's alias when its config is readable.
- Redirects and `tee` to the global git config files (`~/.gitconfig`, `~/.config/git/config`, or the git config under `XDG_CONFIG_HOME`) are refused on every seat. A clone-local config remains distinct.
- The request-doc guard also judges named outputs of `sort -o`, `uniq` and sed scripts, and protected names in potential writers' arguments or input, including interpreter calls by packages-only subagents. A protected relative name in an unknown folder is refused for a lane. On every seat but the designer's, a `sed -f` script from stdin, an unreadable or unparseable script file, or a script with another command ahead on the line is refused. A process substitution in the same segment also triggers the stdin-script refusal. So does a zsh glob group on a `sed -f` line, bare (`tee (sed|txt)`) or glued to a word, since zsh globs it and it can name a script file (sed-f-bare-glob-group; ADR 0288 amendment 1). Sed and perl in-place suffixes containing whitespace are included when judging writes.
- The command reader judges commands in zsh executable glob qualifiers and every word of a GNU parallel template, including readable replacement forms and their input. An unreadable parallel replacement or tag is refused; a template consisting only of replacement strings is judged as the filled command. On seats that judge parallel, `-J` or `--profile`, nonempty `PARALLEL` or `PARALLEL_HOME`, or an unread export name causes refusal. A `HOME` set on the line or exported is not refused on the designer's and other staff seats: the guard judges with it, expanding `~` in the line's words from the HOME the shell has there (a separate `HOME=` statement before it sets it; a `HOME=` prefix on the command does not), and reading what the command reads by HOME (git's global config and aliases) at the line's HOME and at the session's, refusing two different answers. A line that sets HOME to two different values, or to one holding `$`, a backtick or `~`, is refused. On a zoned or walled lane a `HOME` statement or export stays a refused config pointer (ADR 0288 and its amendment 2). Setters of an already exported name, or setters under `set -a`, make its value unknown. `sem` is refused on lane seats and judged like parallel on other seats. Quoted or newline-crossing placeholder spans do not conceal commands. Text in comments and quoted strings, arithmetic shifts and here-strings do not open a heredoc; actual heredoc bodies remain distinct from subsequent shell commands. When the guard cannot safely place an opener or a body inside a command substitution, it keeps later bodies for judgement or refuses the line as unreadable.
- On seats guarding program configuration keys, a command following an export with an unreadable dynamic name, or eval text the guard cannot read or whose dollar or backtick is expanded by the outer shell, is refused. Literal single-quoted eval text is read and judged; static export names remain readable. Exports in readable eval text and `set -a` after shell keywords are carried into subsequent commands.
- When the agent-effort guard refuses a harness routing violation it records a `hooks` fault. After a successful write it calls the shared repeated-fault handler with the session folder's team, or no team filter if none can be derived; a repeated matching reason can send a NOTE to the orchestrator, with shared's owner clause (`Dan` for hooks). A failed fault write or repeat-notice attempt is reported on stderr; the refusal still exits 2. The lead-start dirty-folder check also sends shared fault-log write diagnostics to the hook's stderr.

Outside a request folder, every seat is refused a write, copy or move whose last name component cannot be read because it holds a variable, backtick or substitution, and the docs seat also one whose last name component holds `INTERFACE` in any case (ADR 0289). A glob matching nothing is judged by its literal name. Each copy or move source is brace-expanded and its glob matched in its own folder; every matched name is judged. A source the guard cannot expand is refused when the destination folder cannot be read. A destination glob matching nothing is read as placed, not unreadable. These unreadable-name refusals do not apply to readable SPEC and README names (`refuse_unplaced_interface.py`). This includes shell writes such as `tee "$LOG"`.

After each Bash call of a lane and of its subagents in the lane's Wuji request folder (a zone or attempt folder is not checked),
the zone-guard context check
(`share/claude-hooks/zone_guard/shell_writes_check.py`; SPEC v5.5 §18.2 and §18.3) judges the paths the call changed there
as land's G1 does. A changed path is kept when it is in the lane's zone (a `.` lane with
`owns` has its `owns`; a `.` lane without, the whole repo; any other lane its zone folder and `owns`) or is a lock file,
a `lane_shared` path or the lane's own reference doc, and `refused_by` lets the lane edit it; or when it is a generated
file that crosses (`generated_write`) and `orchestrator_owns` does not name it. A ccjin receipt or tests list that G1's
receipt rule lets cross is kept too. Every other changed path, one in no lane's zone included, is undone and the block
names it. A new untracked file is copied to `<LANE_DIR>/ledger/shell-writes/quarantine/<tool_use_id>/` and removed. A
tracked path has its patch saved there and is restored to the request's base in the worktree and the index (removed
where the base has no such path). A path the call also committed stays in HEAD; the block says so, since G1 refuses it
at landing. Left as they are and named: a path changed before the call, a folder (a nested repository included), a
special file (a FIFO, socket or device, never opened or copied), and a path git cannot restore. The guard is stricter
than G1 in three cases, each a boundary against land: a path `orchestrator_owns` names inside the zone; a zone's
reference doc outside the reference folders; and, for a walled whole-repo lane, a path in another lane's area or a
reference doc named for another lane, which G1 keeps because it reads that lane's zone as the whole repo. The check sees
no write a process makes after the call returns, no other call's write in the same worktree during this one (counted as
this call's), nothing after a call that leaves git unable to read the request's changes (a merge, say), and nothing
after a call during which the request base moved, or HEAD moved to a commit that does not hold the HEAD recorded before the
call (a reset or rebase, say): that call is logged as skipped, nothing is undone and it is not blocked. A call that only
moves HEAD forward onto commits holding the recorded HEAD is still judged. G1 still
judges every path the request lands.

Case: paths match exactly (`V2/x` is not inside `v2`, and a glob is matched with `fnmatchcase`). Case is folded
only to refuse more: a walled lane's `in_area` refuses a case-only match of another lane's area, and `refused_by`
names an owner for a case-only match. A zoned lane (zone not `"."`) never has `V2/x` in its area, and `refused_by`
may name the lane itself for such a path. A whole-repo lane with no other lane's area owns every path.

Not in it, and still the guard's alone (classify's "own" rules): the lane's scratchpad and ledger, `/.claude/`
and `.claude/`, `.ledger.md`, `cargo-target*`, `.test-record-<hex>.json`, a path outside any worktree, and an untracked
file at a worktree's top (one that matches no tracked top entry even with case ignored). They are worktree
housekeeping, not what a push may change. `codeteam preflight-lookup`'s plan record
`<tree>/.test-record-preflight-plan.jsonl` (one JSON line per call: time and files; the plan is the union of its
lines) is not matched by the `.test-record-<hex>.json` rule: `.gitignore`'s `.test-record*` ignores it, but classify
names it exactly and returns "own" (`lib/dan/hooks/zone_guard/classify.py:56`), before the untracked-file-at-the-top check. Nor does
classify say what a push may change: it answers only who owns a path.

### Where Dan keeps its state: never at the top of `~/devlop`

Bob (via creator #43049, 2026-12-22): "Dan's runtime state lives under ~/.local/state/codeteam/ (or the team's own
folder), never in ~/devlop's root, with a one-time move of these two and the launchd plist, and a check that fails if
Dan writes a new top-level entry in ~/devlop."

- **What may sit at the top of `~/devlop`.** A Dan program creates there only a team's own folder, a repo checkout its
  manifest names, the tool installs `bin/codeteam-move` places (`tao`, `wuji`, `jin`, `prebuilt`, `*-backporter`), and
  `.repos`, the store of bare repositories that team manifests and hooks' worktree creation point at. These are
  repositories, not Dan's runtime state.
  Everything else it keeps goes under the state root or inside the team's folder, except two Dan-wide files that more
  than one team and seats outside any team share, under `~/.local/state/ccdan`: the statusline metrics, which hooks'
  capture script writes for every session, and creator's inbox (ADR 0287). A team's `CODETEAM_QUEUE_DIR`, when set,
  names a folder there too, never one at the top of `~/devlop`.
- **One home for the paths.** Every path a Dan program writes under the home folder comes from `dan.paths` (house design
  rule 1). `dan.paths.state_root.state_root(home: str | Path) -> Path` is `home/.local/state/codeteam`;
  `dan.paths.metrics_dir.metrics_dir(home: str | Path) -> Path` is `state_root(home)/ddfactory`;
  `dan.paths.mail_outbox.mail_outbox(home)` is `state_root(home)/mail-outbox`.
  `dan.paths.statusline_metrics_dir.statusline_metrics_dir(home, environ=None, named_user=None)` is
  `CLAUDE_METRICS_DIR` from `environ` when it is set and not empty, with a leading `~` expanded against `home` or
  `~user` through `named_user` (which gives `None` for an unknown user), and returned unexpanded when it holds a NUL,
  names an unknown user or the lookup raises `ValueError`; other lookup exceptions propagate. An empty home is `.` for
  expansion, and the process environment is not read. Otherwise it is `home/.local/state/ccdan/statusline` (ADR 0287).
  `dan.paths.creator_inbox.creator_inbox(home)` is `home/.local/state/ccdan/creator-inbox.log` (ADR 0287).
  `dan.paths.install_root.install_root(env, expand)` is `CODETEAM_INSTALL_ROOT` (named through `env_name`) when it is
  set and not blank, else `~/devlop/team-dan/design/dan`, passed through `expand` (creator #62139; ADR 0287).
  `codeteam-statusline` leaves an existing `CLAUDE_METRICS_DIR` in the environment and supplies no default of its own;
  the capture hook uses the shared statusline path default. `codeteam-move` resolves the install root through
  `dan.paths.cli install-root` and exits 2 if resolution fails, HOME is empty, or the resolved root is not beneath HOME.
  On a non-Mac node it creates the install root and copies the install from the Mac, using the root relative to HOME
  as the remote source and the resolved root as the local destination.
  These functions are pure and create no folders. The caller passes `Path.home()` at the edge and creates what it writes. A program that builds a home path of its own
  breaks rule 1, and the change reviewer lists it.
- **The check that fails when Dan writes a new entry.** It is a test of Dan's code, not a scan of the machine:
  - Every test that runs a Dan program under a temporary home ends with one shared assertion, kept once at the lowest
    level its callers share. The assertion lists `HOME/devlop`'s top and fails, naming the entry, on anything the test
    did not set up itself. Each move order's ZIT is such a test, and so is each end-to-end test at the program.
  - So a new writer under a new name fails in the first test that runs it.
- **`codeteam-check-team`'s `~/devlop` row** (`lib/dan/runtime/check_team/devlop_root.py`) reads a live machine. Kept
  as one list, it names each entry Dan wrote at the top of `~/devlop` before the move, with the lane that moves it:
  - `team-links` (runtime);
  - `.codeteam-hosts.json` (shared: `load_hosts` adopts the old file into `dan.paths.mail_hosts`, and is its one
    mover; runtime's writers, `codeteam-move` and this row, only use `dan.paths.mail_hosts`; Kong via shared #43672,
    Orc-Dan #43871; ADR 0186);
  - `.codeteam-mail-outbox` (shared);
  - `ddfactory` (hooks);
  - `sandbox` (loop).

  It prints a FIX row for each one present, and a pass row when none is present. It reads only and moves nothing. A
  directory entry does not say which program made it, so this row cannot find a new name, and it does not try to:
  the shared test assertion above does that.
- **Not an allowlist of the owner's repos.** `~/devlop` is the owner's own working folder on every machine. A list of
  the repos that may sit there would fail at each new clone, and would differ from machine to machine.

### Reinstalling a launchd job

Programs construct `dan.adapters.launchd.Launchctl` with process, files and clock ports and the user's UID.
Land and Herdr use `dan.program.services.launchctl` to bind the text-mode command runner and inherit stdin.
The default poll interval is 0.2 seconds and the retry delay is 2 seconds. Logic takes a `dan.ports.launchd.Launchd`.

- `reinstall(label, plist)` retires the previous label for jobs under `com.codeteam.`. If the previous job
  stays loaded, the current job is untouched and the result is
  `ReinstallResult(False, "<old label> is still loaded after its bootout")`. Other prefixes skip retirement.
  The installer requests bootout of the current job, waits for it to unload even if bootout fails, then
  runs bootstrap. The frozen result has `installed=True` and `reason=None` on success.
- The adapter's `wait_for_bootout(target)` calls `launchctl print` until the first nonzero exit, sleeping
  only between attempts. Reinstallation has no poll limit. The adapter's `bootstrap(domain, plist)` retries
  once after a failed command. A second failure returns the stripped stderr, including an empty string.
  Installation reports `ReinstallResult(False, "launchctl bootstrap failed: <stderr>")`.
- `retire_old_label(label, agents)` boots out `gui/<uid>/<old>` and removes both the file named
  `<old>.plist` and every plist with that Label. The current job and its plist are preserved. A successful
  bootout waits for unloading. A failed bootout checks whether launchd still has the job. Retirement
  returns true only once the old job is gone.
- `old_job_installed(label, agents)` checks the filename and plist labels without querying launchd.
  `old_job_present(label, agents)` also checks the loaded job if no plist was found.
- `installed_jobs(prefix, agents, program=None)` returns label and path pairs in filename order for labels
  starting with the prefix and a dot. When given, the program must be in ProgramArguments. Unreadable
  and invalid plists are skipped. The queue runner and watchdog retire each old label for this checkout’s
  program, including suffixed jobs. A job still loaded refuses installation with exit 1.
- `dan.model.jobs` defines `PREFIX` (`com.codeteam`), `OLD_PREFIX` (`com.bob`) and the runner `LABELS`.
  Its `old_label(label)` maps `com.codeteam.codeteam-land.x` to `com.bob.codeteam-land.x`. A missing
  current prefix or dot raises `InvalidLabel`, a `ValueError` and `LaunchdError`, before retirement.
  `dan.buildq.settlement.runner_jobs(repo, agents, files=...)` reads both prefixes, preferring the current
  copy when both name the same job.

### Build queue runner labels in `dan.buildq.launch`

- `buildq_labels(root, qdir, agents, *, files, expand) -> list[str]` returns the `Label` of every launchd plist in `agents`, in name order, that runs
  `root`'s `bin/codeteam-buildq` (a `ProgramArguments` entry) on the queue `qdir`. A plist's queue is its
  `EnvironmentVariables` `CODETEAM_QUEUE_DIR`, else `run/queue` beside `bin/` under `root`; a runner of the same program on
  another queue is left out. A plist that cannot be read is skipped, a truncated XML plist included, as is one that is
  not a plist file, is not a dict, or has no `Label`.

### Process liveness through `dan.ports.proc.Proc`

Programs supply `dan.adapters.proc.ProcAdapter`. Its `pid_alive(pid, *, started=None)` rejects invalid,
nonpositive, absent and zombie process IDs. Another user's process may be alive. A known process start later
than the job's whole start second means the PID was reused. If the kernel cannot report process state, the
kill-zero probe supplies the answer.

### share/codeteam_source_mtimes.py: a cloned tree's unchanged files take their source's mtimes

Import by path as above: `from codeteam_source_mtimes import source_mtimes`. Pure stdlib.

- `source_mtimes(source_tree, dest_tree) -> None`: call it once after build output is cloned into a new tree. Each
  regular file under `dest_tree` whose counterpart at the same relative path in `source_tree` is a regular file with
  the same bytes takes the source file's mtime (nanoseconds; its own atime is kept), so cargo reads the cloned build
  output as fresh. Changed files, files missing from `source_tree`, and symlinks keep their mtimes. Folders named
  `.git`, `cargo-target`, `target`, `DerivedData`, `.build` or `node_modules` are not walked, at any depth
  below `dest_tree`. Commit times are never used. An OSError on one file skips that file; a `source_tree` that is
  not a folder changes nothing.

### Landing manifest reader

- `dan.manifest.v54_refusal.v54_refusal(manifest)` returns `"v5.4 landing no longer exists; remove v55 = false"` when `[land]` is a table with `enabled = true` and the v5.5 resolver does not select v5.5. Otherwise it returns `None`.
- `dan.manifest.landing.jin_explicitly_off(team)` is true only for an integer `[land] jin = 0`, not a boolean. `jin_off_team_tree(team, folder, team_root)` requires Jin to be explicitly off and the string folder to be lexically relative to the nonempty string team root. A non-absolute team root raises `ManifestError`.

### Release-line manifest readers (SPEC v5.5 §25)

- `dan.manifest.branch_lines.branch_lines(m)` returns `BranchLine` values. Without `branches.lines`, it returns one line using `base` (default `main`) and the optional flat candidate. With `lines`, it requires a nonempty array of tables with unique, nonempty `develop` strings, optional nonempty `candidate` strings and no per-line `main`; invalid input raises `ManifestError`.
- `dan.manifest.branch_lines_mismatch.branch_lines_mismatch(m)` returns a reason when a declared lines array has no `base`, or when `base` or a present flat `branches.develop` or `branches.candidate` differs from the first line; otherwise it returns `None`. Invalid lines raise `ManifestError`.
- `dan.manifest.check_branches.check_branches(text)` parses the manifest, refuses table-header forms of `branches.lines`, applies these checks and refuses more than two lines with candidates. A refusal raises `ManifestError`.

### Seat names in `lib/dan/manifest/seats.py` (SPEC v5.5 §24.3)

Runtime code, hooks and zone tests import `seat_name` from `dan.manifest.seats`.

- `seat_name(manifest: Mapping, seat: str, zone: str | None = None) -> str` returns the configured value
  from `manifest["seats"]`, including an empty string. Missing keys use the defaults below.
- The eight keys and their defaults are `orchestrator` (Orchestrator), `designer` (Designer), `reviewer` (Reviewer),
  `lander` (Lander), `publisher` (Publisher), `security_reviewer` (Security reviewer), `coordinator` (Coordinator)
  and `docs` (Docs).
- A coordinator with a zone gets the suffix `-<zone>`. Other seats ignore the zone.
- An unknown key raises `ValueError`. The lookup ignores `orc_name` and `guard`.
- The loop uses `loop_seat_name` to treat blank names as missing. Its separate `docs_review_seat_name`
  lookup defaults to `docs-review`.

### Manifest answers written in place by `dan.manifest.with_keys` (shared's manifest-blank-key-in-place, a868ee73e)

Runtime's `init` writes a team's answers into its manifest text through this one function.

- `with_keys(text: str, top: dict[str, str], branches: dict[str, str]) -> str` returns the manifest text with the
  `top` keys added before the first table and the `branches` keys set under `[branches]`. It adds that table at the
  end when it is missing.
- A `[branches]` key whose value is blank or whitespace only, such as `main = ""`, is replaced on its own line where
  it stands. A key that already holds a non-blank value is not overwritten: the result would change another value,
  so the call raises `ValueError`.
- It checks its own result: the new text, parsed, must equal the old values plus the new keys. Any other difference
  raises `ValueError` and nothing is returned.

### The checkpoint remote and why there is none, in `dan.manifest` (shared's checkpoint-remote-reason, 09082013c)

This is the one `heads_remote` reader that SPEC v5.5 §25 step 3 and §5 step 6 name. Land's zone push and
`checkpoint_remote`, and runtime's `mirror_target`, read the remote through it.

- `checkpoint_remote_reason(manifest: dict) -> tuple[str | None, str | None]` returns the checkpoint remote and,
  when there is none, the cause:
  - `local_only` set: `(None, "local_only")`. This wins when `heads_remote = "none"` is set too.
  - `heads_remote = "none"`: `(None, "heads_remote none")`.
  - A local path or `file://` URL: `(None, "local remote <value>")`. A value beginning with `.`, `/`, `~` or `file://` is local.
  - Otherwise the stripped `heads_remote` value, or `origin` when it is unset or blank, with cause `None`. This manifest-only reader does not check whether a named remote exists.
- `checkpoint_remote(manifest: dict) -> str | None` returns the first item of that pair.
- `save_push_state` and `runtime_settings` accept a keyword `checkpoint_cause`. With save-push on and no remote,
  a cause beginning `local remote` is returned as the off reason; absent or other causes give `no remote`.
  With the switch off the reason is `save_push off`. `save_push_answer` passes the cause from
  `checkpoint_remote_reason` to the settings reader.
- **One save-push reader** (wuwm#25; SPEC v5.5 §32 step 7). Shared's `dan.wujiflow` holds the only reader of the
  save-push answer. One call resolves the checkpoint remote's URL through the git port and returns the URL and the
  answer together: `dan.wujiflow.save_push_answer(git, repo, manifest)` returns `(url, on, reason)`. It passes
  `checkpoint_remote_reason`'s cause to `runtime_settings(..., checkpoint_cause=)`. With no checkpoint remote,
  whether from `local_only`, `heads_remote = "none"` or none configured, save-push is off with reason `no remote`
  (shared 33cc5edb1, 107a63577; ADR 0287), except that a cause that starts
  `local remote` gives save-push off with that cause, unchanged, as its reason (ADR 0287). And
  `dan.wujiflow.save_push_switched(git, repo, manifest)` is built on it. The loop, runtime's
  settings and every other caller take both from it and build no URL of their own; runtime settings also expose the
  reason it gives. The loop's `open_team` reads this answer once and passes it to `Team`, whose constructor requires
  it and takes its save-push boolean and reason from it rather than resolving the remote again.
  - With the switch on, the remote is resolved first, as SPEC v5.5 §5 step 6 orders it: a remote the repository has
    is judged by its configured URL, whatever its name, a slash included. The name's own form is judged only when no
    such remote exists.
  - It reads **on** only for a network URL: a colon before the first slash, not `file://`, whether it is a remote's
    configured URL or a value given as a URL with no such remote.
  - It reads **off**, with its reason, for a local path or `file://` URL, a remote with no URL, a URL that is the
    empty string, a name the repository lacks (`missing remote <name>: no such remote`), a value with no such
    remote whose part before its colon holds `/` (a folder path: `local remote <value>: <value>`), a missing
    repository folder, and any Git error (`save_push_state.py`; ADR 0291). A team still opens in each case; it opens with save-push off.
- `lock_wait_deadline(team)` reads `[land] lock_wait_deadline_s`, defaulting to 1800 seconds. It accepts numbers below the clock's `DURATION_BOUND` (9223372036.854776 seconds), including zero, negative numbers and negative infinity. It raises `ManifestError` for a non-number, NaN, positive infinity, a value at or above the bound, or a `[land]` value that is not a table.

### Standing-seat recovery and handoff paths

`dan.paths.handoff_path.handoff_path(ledger, *, read_exists=None)` returns `<ledger>/reports/handoff.md` for writes and by default. For a read with an existence callback, it prefers that canonical path, falls back to `<ledger>/handoff.md` only when the canonical file is absent, and returns the canonical path when neither exists. The legacy file is not moved or deleted. The zone start hook uses the same selection and names a handoff only when one exists.

A fresh standing-seat launch carries recovery instructions before the seat acts on mail: read its role, mission or milestone and any handoff, then its MOOT history. If recall is incomplete, unavailable or fails, it may use an authorized previous local transcript only after verifying that both team and seat match; without prior local work it continues from the role, mission and current records. It reconciles newer instructions and actual repository, landing, folder and agent state, reports differences in its first message, preserves holds until lifted and reads the result of a completed action rather than repeating it. Fresh Codex launches put the recovery instructions in their profile; fresh native launches and Claude launches include them in their startup material. A resumed session retains its existing resume path. Compaction recovery directs the seat to recover before acting on mail; a queued resume renders the recovery order before commands or mail and identifies the old recovery command for reference rather than asking the seat to repeat it. This introduces no new gate (SPEC v5.5 §34).

### Transcript lines and mail paths

- Transcript `tail_lines` and string `parse_lines` split on CRLF, lone CR or LF. Unicode line separator, paragraph separator, next-line, vertical tab and form feed do not split a record. The bytes path of `parse_lines` uses byte line splitting.
- `MailRoute.home_relative` recognizes paths below home or its real path. If neither matches, it resolves the parent folder and tries again, leaving the final path component unresolved; a path outside home returns `None`.

### Runtime role text and mail-forward fault notices

- Rendered seat roles and their generated values name actions rather than numbered gates or stages, while preserving machine-read output text and placeholder keys. Every seat's role asks updates to name the change, what ran, the result, any blocker and who acts next. The zone coordinator's lead brief includes the Codex reviewer `task_name` format `<kind>__<unit slug>[__<n>]`, with kind `counted`, `join` or `resume` and a lowercased slug whose runs of other characters become `_` (SPEC v5.5 §33 step 3).
- The rendered zone lead brief directs every lead, including a cached launch, to run change and spec-guard reviews together on the same revision after the plan check. The same lead fixes demonstrated broken behavior, blocking performance, new duplication and misplaced code before joining; only corrections and introduced regressions are rechecked, with unaffected results reused. Unresolved defects return unjoined to the coordinator. Advisory, security and other nonblocking suggestions go in the hand-back for the coordinator to note to the designer; security findings also have severity, location and owner recorded and are raised to the orchestrator. Request findings get no automatic order or squash trailer. Integration review stays separate (SPEC v5.5 §7 step 3; ADR 0298).
- On a recorded `forward-failed` fault, the machine-wide mail forwarder calls the shared repeated-fault handler with tool `ccdan mail-forward` and no team filter. It sends any repeat notice through the say door to `Orc-<tool owner>`; the shared handler supplies the owner clause. An exception in that attempt is logged as `repeated fault not raised: <error>`.

### Shared feature graph contract

`dan.ports.feature_graph.FeatureGraph` defines parent and zone-child records and direct producer dependencies. The delivered `MemoryFeatureGraph` is a contract stand-in, not a production graph adapter. Its feature view sorts children by ID, includes withdrawn children, and reports direct unmet dependencies; a withdrawn producer never satisfies one. A parent is ready only when it has at least one nonwithdrawn child and all such children are closed with no unmet dependencies. A partial read raises `FeatureStoreFault` rather than returning not-ready.

A child cut names existing sibling producers. Duplicate cuts report `record-exists`, and IDs differing only by case report `id-clash`; an absent parent, invalid dependency and store fault have distinct typed errors. Adding an existing edge is a no-write success, even for a terminal child; a new edge to a terminal child is refused as `transition-not-allowed`, and unknown siblings and cycles are refused. Closing follows zone-push read-back, not publication. A cleanup failure remains separately pending after closure, and cleanup resolution is repeatable.

Land currently binds its own locked, per-team local feature-store stand-in, not a ccwkolib production adapter. It records a child under an existing parent and can add missing sibling producers to an open child. It records results for joined children against the child's joined tip and digests of producer zones' owned files. A ready feature's approved squashes are grouped for landing in producer-first order; a nonwithdrawn child must be in the group or already published, otherwise the feature waits as a whole. Existing named sets can still finish under their earlier rules. These are the delivered Land behaviors; the feature-parent target and pending port are described in SPEC v5.5 §17.

### Shared lifecycle observations

`dirty_folders(files, git, records, *, publication=None)` returns a `DirtyScan` with residue and open folders separately, plus unreadable-record information. Folder and build-output rows carry request and zone identity and lifecycle state; kept folders are omitted. A retired request without a join is classified `retired-before-join`. No folder or build-output row comes from a retired record when any record for the same tree (paths compared normalised) carries `held`; when a record for that tree has the file-name stem of an unreadable record, or the tree is a `wo/<zone>/<stem>` folder an unreadable record names; when two records claim the tree and do not agree on one valid cut (request, zone, workspace, branch and a `cut` time with an offset, compared as an instant; a `wo` field, if present, matches the file name); or when the retired record has `retired_reason` and no `removed_by`. Rows from records in other states, and unreadable-record rows, are unaffected. For rows already classified as joined, an optional `PublicationReader.observe(zone, request)` supplies Land's `push-pending`, `published` or `failed` observation and any failure step and reason. Open and unreadable records do not consult Land and cannot be relabelled by those observations. `push-pending` means zone tests passed and push read-back is pending; a joined record alone does not establish publication. This interface supplies evidence; the hook applies its own policy.

### Land open-order reads

Land's `OpenOrders` port groups reads of work-order records, their lifecycle states and outcomes, docs stamps, reland records and landing sets. `LocalLanding` selects `LocalOpenOrders`, which reads the team's landing files through `ports.files`; the in-memory test stand-in uses the same local queries over fake files. A shared contract suite exercises both implementations. Landing consumers use the port for these reads; the separate publication reader below retains its `files` and `team_root` interface.

The local implementation distinguishes live, landed and retired work-order files. Its readable live-record scan sorts by filename and skips unreadable or malformed records and closed files; the live-first scan places live records before landed and retired records. Direct live and retired reads raise on missing or unreadable or malformed files. The docs-stamp lookup selects the first eligible name in sorted order, excluding the given name and stamps already landed or retired. Missing live sets return an empty mapping; a missing retired set returns `None`.

### Land publication reader interface

The Land implementation of the shared lifecycle observation interface is described here; the lead-start hook consumes it as described under the agent-effort guard below.

Land's `publication_reader(files, team_root)` creates that reader over `<team_root>/land/wo`. Its `observe(zone, request)` checks live, retired and landed request records in that order and returns `(state, step, reason)` for a matching joined record with a recognized observation, or `None` otherwise. An unreadable, symlinked, open or mismatched current record does not fall through to older history. Land records publication on the request only after publication read-back, recording whether the read-back was remote or local; successful publication clears its earlier failure evidence.

### Harness routes and availability

`seat_harness` defaults an unspecified seat to `claude_code` and refuses explicit values outside `claude_code`, `codex`, `agy` and `grok`. Model routing permits Claude models on Claude Code, Grok models on Grok Build, and Neon and Helium models on agy; manifest narrowing can remove routes but cannot widen these family routes. OpenAI models retain their Claude Code and Codex routes. `available_harnesses(proc)` probes each configured CLI with `--version`, a 10-second bound and discarded output; only exit-zero probes are available, while process errors and nonzero exits are excluded. Resolution of an unavailable required harness reports `harness-unavailable` naming its CLI rather than substituting a different harness.

A model-only cross-vendor helper with exactly one allowed native harness selects it as a peer: Grok uses Grok Build, and Neon and Helium use agy. An explicit incompatible harness is refused rather than overridden; manifest narrowing and harness availability still apply. The Neon/Helium parent's delegation restriction is unchanged.

### RIT file selection

`dan.testsel.defines_selected_test(text, selector)` recognizes definition names beginning with the literal selector, optionally after `test_`, using Python `def`, Rust `fn`, Swift `func` or JavaScript `function`. It also recognizes named JavaScript generators, including async forms and whitespace around `*`; a star is not accepted after the other definition keywords, and `function` embedded in a word or preceded by `$` is not a keyword match. It masks supported quoted strings and comments rather than matching bare mentions. RIT root selection applies this matcher to files under test-folder roots, skipping build and hidden folders and unreadable files; a root without a selected definition is not included. Land also uses the matcher for RIT selected-nothing decisions: a selector appearing only in imports or strings does not make a file a selected RIT.

For test-result carry after a move, a Ting traversal cut short by depth is incomplete and refuses carry with its original reason. An unrecognized completeness reason also refuses carry and retains its kind and detail; unknown reach does not establish that a result can be reused.

### Native agy and Grok launch interfaces

- `dan.runtime.native_launch_argv.native_launch_argv(binary, folder, selection, thread_id=None)` builds interactive arguments for agy or Grok using the selected model. Agy inherits the pane's working directory and resumes with `--conversation`; Grok receives the folder with `--cwd` and resumes with `--resume`. A thread argument is added only when supplied. Other harnesses raise `ValueError` with an unavailable reason; neither builder uses a generated profile.
- `dan.runtime.native_pilot_binary.native_pilot_binary(harness, record_path, *, files, proc, read_record)` selects only the binary recorded for agy or Grok in the explicitly named pilot record. It requires an absolute executable path and a successful `[binary, "--version"]` call bounded to 10 seconds. A missing or unreadable record, unrecorded harness, missing or non-executable binary, failed version call or unsupported harness raises a harness-specific `ValueError`; it does not substitute a host binary, PATH lookup or another harness.
- The loop has agy and Grok seat drivers. They resolve the selected model and a recorded executable before pane creation, refusing unavailable or unknown harnesses rather than starting Claude instead. The team binds the runtime native binary and argv providers above for the loop's use. After the first turn, further delivery is held until model evidence passes: Grok's reported usage must name Grok models; agy must report the selected model, with a matching selection echo accepted when no answering model is reported. Missing or mismatched evidence records a fault and stops the assignment.
- `codeteam2 helper <seat> <agent> <prompt>` dispatches a Codex seat's Claude-model helper through a separate `claude -p` process, using the agent's instructions and model from its Codex agent TOML or, when absent and configured, its Claude role file. An OpenAI helper is directed to `spawn_agent`; unsupported models and unavailable helpers are refused rather than substituted. Codex crew inventory does not require native TOMLs for Claude-only roles. Runtime appends helper instructions to each Codex orchestrator, assistant and lane role using its seat key, not its display name; the manifest and `CODEX_HOME` are inherited, not passed as command arguments. Non-Codex roles get no such addition.

### Delivery ownership in rendered roles

Runtime squash `rlyzrrvqukuqqzmvrtkkolspnssrttxm` renders the shared delivery-ownership guidance from
`roles/delivery-ownership.md` once for the orchestrator, Director, Designer and Backporter, with only the matching
seat's duty; unrelated roles do not receive it. The shared guidance retains ownership until delivery, cancellation or
an accepted transfer, and asks the seat to establish the next action and resumption trigger before yielding. The
Director oversees delivery, the orchestrator assigns implementation, the Designer resolves design ambiguity, and the
Backporter follows assigned candidate delivery through verified artifacts. The Backporter's guidance preserves existing
holds and release limits: a candidate assignment does not authorize stable publication, automatic redispatch or a
new watcher.

### Codex policy and installed configuration

- `dan.manifest.read_codex_policy.read_codex_policy(files, home)` reads `<home>/.codeteam/codex-launch-policy.toml` and returns the selected `CodexPolicy` with its pinned provider table. A missing file returns `None`; an unreadable file, invalid TOML, invalid shape or mismatched provider raises `CodexLaunchRefused` with a fixed reason and path rather than policy contents. The reader does not resolve the environment variables named by the policy. The provider table requires nonblank `name`, `base_url` and `wire_api` strings and an `env_http_headers` table. `env_key` is optional but must be a nonblank string if present; `requires_openai_auth` is optional and must be the boolean `false` if present. There must be an `env_key` or at least one header, whose names and environment-variable values are nonblank strings. Other provider keys are refused.
- The team's selected provider table must match the policy's pinned table in key presence and values, including the type of each provider-table value; for example, integer zero does not match boolean `false`. Missing, added or changed pins are refused.
- In the team's Codex configuration, the optional marketplace table must name only `dan-<team>` and contain exactly `source_type = "local"` and `source = "<team_root>/team/codex"`, with a normalized absolute team root. If present, `[features.multi_agent_v2]` contains only `enabled = true`, and `[agents]` contains only a positive integer `max_depth`. Foreign marketplaces, malformed tables and additional keys in these settings are refused; the other launch-check rules in SPEC v5.5 §33 still apply.
- `check_codex_launch` accepts the optional keyword-only `approved_repo_root`. In addition to trusted project paths under the team root, it admits that exact normalized absolute repository path, including when it is outside the team root, only with the project table `trust_level = "trusted"` and no other key. The exception does not extend to external siblings or descendants; omitting the argument preserves the team-root check. `codex_profile_write` forwards this optional root to the launch check.
- `codex-trust-copy` validates the team's Codex seat launch folders and existing project tables before copying hook trust or recording the hook hash. The pilot `CODEX_HOME` must be an absolute in-team path resolving inside the team root, not the global Codex home; its `config.toml` must not be a symlink. Seat folders must be within the team root both lexically and after resolution. If a seat's worktree is a non-prunable linked worktree listed by the manifest repository, the exact repository root is also a trust target. Project keys must be normalized absolute paths; each project entry must be a table with no keys besides `trust_level`. Entries outside the targets must already be trusted and lie inside the team root or be the exact approved repository root. Target entries are set to `trusted`, preserving other parsed settings. A validation refusal occurs before hook trust or hash writes; a later project-config write failure can occur after those writes. When there are no Codex seat folders this project-trust step is skipped.

### Codex launch: verified repository root

Before writing a Codex profile, the scheduler expands the manifest repository path and asks the Git port for its worktree list. It passes that repository path as `approved_repo_root` only when the seat's cwd is not the repository path and exactly equals a non-prunable worktree path after the list's first entry. A main worktree, a descendant of a linked worktree, an unmatched path or a `GitError` yields `None`, so the launch check receives no external-root exception. `v2/tests/test_scheduler_codex_exact_root.py` covers linked, main, descendant and Git-refusal cases.

### Shared package paths

- `dan.paths.code_package_folder(files, path, repo_root)` resolves the path and repository root and returns the nearest enclosing folder below the root with a `Cargo.toml`, `Package.swift` or `pyproject.toml` file. A path naming one of those markers below the root returns its parent; the root itself and paths outside it return `None`. An unreadable marker is skipped.
- `dan.paths.codex_home(environ, expand)` expands `CODEX_HOME` and returns it as a `Path`. An absent, empty or
  whitespace-only value raises `dan.model.codex_launch_refused.CodexLaunchRefused` with reason `codex-home-unset`
  and detail `CODEX_HOME`; it does not fall back to the account's Codex home.
- `dan.paths.is_fixtures_path(parts)` recognizes a path component named `fixtures` case-insensitively. `dan.paths.check_prefixes.CHECK_PREFIXES` holds `dan-proof-`, `dan-tool-check-`, `dan-base-reds-` and `dan-zit-`.

### Shared file creation

`LocalFiles.create_exclusive(path, data)` stages the complete payload in the target folder, then hard-links it to
`path`. It returns True on creation or False if the target already exists; the target is never visible with a partial
payload. Other filesystem errors, including a refused hard link, raise `FileError` naming the target. Temporary-file
removal is attempted after the link operation.

### Shared lock waits and fault records

- `dan.failures.bounded_lock` waits at most its bound for the requested lock. On a stall it records the measured wait as a `lock-wait` fault when possible and raises `FileError` with `errno.ETIMEDOUT` and the lock path; it does not retake the lock without a deadline. The fault-log lock receives only the time remaining in the same bound. Failure to write the fault does not replace the timeout error.
- When the fault-log lock cannot be taken, `append_fault` makes an unlocked append and preserves the reason, adding `detail="unlocked"` to the fault line. `append_unless_logged` likewise uses a best-effort unlocked scan and append after its lock times out. A fault line includes `detail` only when supplied. `append_fault` stamps each record with a fresh ID from `clock.new_sid()`. Formatting includes `id` when present; parsing retains a string ID and treats a missing or non-string ID as absent. Records without an ID retain the previous fault-line format. Unreadable-record logging includes Dan's version but deduplicates a record regardless of the version on an earlier line.
- `append_unless_logged` accepts an optional `then` callback, called with the appended record after the write while the fault-log lock is held. On the timeout fallback the append and callback run unlocked. A duplicate that is not appended does not invoke the callback; callback exceptions propagate.
- If `append_unless_logged` encounters an OS error writing the fault log, it prints `Could not write the fault log <path>: <error>.` and returns `None`. Its optional `stderr` sink, also accepted by `log_unreadable_records`, receives that line; without one it uses standard error at call time.
- `bounded_lock` accepts optional `orchestrator`, `team` and `send` arguments. After recording a stalled lock it attempts a repeated-fault notice when both orchestrator and send are supplied; a notice failure does not replace the timeout. Repeated-fault detection matches the reason and, when a team is supplied, the team derived from the record's folder; with no team it matches the tool machine-wide instead. It alerts on a second matching record within an hour, at most once per reason per rolling hour, and names the tool's owner (or `Dan` if no owner is known). `raise_repeated_fault` accepts an optional `record`: when supplied it finds the record by ID, or by its fields when it has no ID, and judges the matching log records in file order up to and including that record; later lines cannot change its verdict, and an absent record sends no notice and returns false. Without a record it judges the newest matching record in time order. `bounded_lock` supplies the record it just appended.
- Wuji's held-lock wait reports one `lock-wait` fault, when a fault log is configured, after its `bound` seconds (1800 by default), measured from the first held answer. Other than the save-push deadline, the wait continues after reporting. Save-push instead has one 600-second default deadline from the call's start, including held-lock retries; each child gets the remaining time, and expiry raises `WujiRefused` with outcome `timeout`.

### Codex seat launch

- Before creating a Codex seat's pane, the loop prepares its profile using the seat's role, model and working folder, the team's Codex home and installed plugin, and the Codex binary and hooks hash from the install record. Each preparation reads the host policy through `read_codex_policy` and passes it to the profile writer, so a policy change takes effect on the next launch. A missing policy is refused as `policy-missing`; an invalid or unreadable policy uses the reader's refusal reason. A preparation refusal leaves the seat unstarted rather than falling back to Claude. The loop records and logs the refusal, suppressing repeated reports of the same reason in an episode.
- After the pane is created and before starting the seat, the loop rechecks the prepared profile against its content-derived name and the installed hooks against the recorded hash. A changed or unreadable profile refuses the start as `profile-changed`; changed or unreadable hooks refuse it as `codex-trust-stale`. The recorded Codex binary is also probed with `--version` under a five-second bound. A mismatch or unreadable version records a fault only when launch verification succeeds; the version fault does not refuse that launch.
- The Codex launch script executes the prepared Codex argv instead of Claude's argv and exports the resolved `CODEX_HOME`. The Claude settings cleanup line is confined to Claude scripts. A recorded Codex thread is used for resume; without one the launch is fresh. The loop does not put queued mail into the Codex launch script's first prompt.
- The Codex hook dispatcher and the SessionStart thread-recorder entrypoint each locate Dan's `lib` relative to their installed script, without requiring inherited `PYTHONPATH`. This describes those two entrypoints, not every child hook the dispatcher can launch.
- The seat's launch id is not a Codex thread id. Before a thread is recorded, a fresh seat's oldest waking mail is included in the offered bundle even when older quiet mail fills the cap. The first mail waits until the Codex composer is visible, focused and empty, then is typed into its pane; ride-alongs and no-wake mail wait. After successful submission it is marked delivered. Later mail waits until the thread is recorded, then delivery uses that thread. A typing refusal holds the whole offered batch. If a successfully typed first mail starts no turn, it is held with the existing no-turn notice rather than typed again. `/compact` and `/clear` remain pane commands and do not consume the first-mail opportunity. An idle-clear restart queues its `/seat-resume` command as runtime mail instead of dropping it.
- If Enter fails after Codex text was typed, the offered batch is held and a `codex-enter-failed` seat fault is recorded; the pending Enter blocks further delivery while it is resolved. The loop can submit its own remaining paste with Enter or confirm submission from a matching user message in the seat's own rollout. When the composer is empty and no submission evidence is found, held selected mail returns to the queue for another attempt; an absent composer does not by itself requeue it. Unconfirmed typing is retained so later evidence can prevent a duplicate delivery.
- Codex pane delivery types into the resolved pane, waits one second, and sends Enter by that same pane ID. The pane port's `agent_type(target, text)` returns the pane ID it typed into; `agent_send_keys(target, *keys, by_pane=False)` addresses an agent by default, or a pane ID when `by_pane=True`. Claude's named-agent key delivery is unchanged.
- The loop recognizes the Codex folder-access trust dialog as well as the hooks trust dialog. It holds input and records a `codex-trust-prompt` fault once per episode rather than answering the prompt.
- Codex, agy and Grok pane seats use their pane for exit, exit-confirmation and other control keys; Claude's named-agent sends are unchanged. A new `/exit` waits for an available empty composer. If its Enter is refused after typing, the loop retains the typed exit, start and pane for Enter-only recovery rather than retyping it; recovery requires the same pane and a composer showing exactly `/exit`. Agy and Grok use their draft reader to verify the composer and do not type over an unverified owed exit. Trust prompts and a person's unsent draft hold the relevant controls.
- Pane refusals share a seat-start episode across stop, delivery and control keys. Automatic retries wait for an exponentially increasing deadline up to the configured cap; a person's explicit request may attempt a send ahead of that deadline without clearing it. A successful send at or after the deadline ends the episode. The loop records at most one seat fault per episode; a refused mail Enter remains owed and continues to hold the affected mail.

### Scheduler repeated faults and mirror-overrun cursor

- When a Codex seat's home is refused during turn lookup or plugin-root lookup, the lookup returns `None` and the tick continues. The scheduler attempts to record a `codex-home-refused` seat fault on the first refusal in an episode and logs the refusal's own reason in the loop log. Further refusals on that seat's record do not repeat the attempt; a successful home lookup clears the episode marker. A successfully recorded fault participates in the repeated-fault notice below.
- A refused Codex home during the crew-agent check returns `None` without logging the refusal or resuming agents; the check remains due and can run again on a later tick.
- For a seat fault or an unreadable restart, the scheduler creates the fault-log folder and holds the bounded fault-log lock across the append and the shared repeated-fault handler, using the loop's fault-log tool and a team derived from the seat's recorded folder or, for a restart, the team directory. If the lock times out, it appends the original fault line unlocked and logs the unlocked write; that invocation does not check for repeats or send a notice for the original reason. The bounded lock attempts its own lock-wait fault record and repeat check. If the repeat check fails after a locked append, the scheduler logs that the fault was recorded and the check failed, and the tick continues. Mirror-overrun checks likewise pass the loop's tool and the team derived from the team directory.
- The mirror-overrun check persists `_backup.fault_seen` as the tick's whole second and `_backup.fault_seen_count` as the number of fault records seen in that second. It reads from the previous whole-second mark through the current time, excludes the already-counted records at the mark, and makes at most one repeated-fault call per tick when fresh records include a `mirror-overrun`. The first observation establishes the mark without a call. The mark survives restart, so a later check can consider records written while the loop was down. For an old mark without a count, the mark is rounded down and all records at that second are treated as already seen; this can omit later records in that second.

### Patrol's git ports in `dan.ports.patrol` and `dan.ports.scheduler` (shared's patrol-git-checkout, ca0589cc4)

- `PatrolPorts.git` and `PatrolPorts.session_git` are `dan.ports.git.GitCheckout`, so patrol can read a tree's status,
  untracked files included, as well as its history. Loop's patrol reads whether an agent's tree is clean through them.
- `dan.ports.scheduler.SessionGit` is `GitCheckout`, `GitRefs` and `GitRemotes`, so `SchedulerPorts`' session git
  stays a subtype of the patrol's. `GitAdapter` and `FakeGit` satisfy both.

### Crossing receipt paths in `dan.jin.crossing`

`passing(tree, files, *, status, exists, read_text, matches, head_blobs)` returns the subset of paths
allowed through the G1 walls. The caller supplies ccjin status, file lookups and the Git tree listing.
Only `validation/jin/<folder>/<name>` paths in a folder with one accepted receipt qualify. A receipt can
name the current or earlier tests list. A removed 16-hex receipt or tests list also needs a receipt blob
for that check in HEAD. See `zone/tests/test_codeteam_jin_receipts_passing.py`.

### Installer records in `dan.team.install`

- `install_record(path=None, *, files) -> dict` reads the record that `codeteam install` writes (SPEC v5.5 §25). With no `path` it reads
  `DEFAULT_PATH = "~/.codeteam/install.toml"`, and `~` is expanded each time it is called; `path` may be a `str` or a `Path`. The constant's definition is `dan.paths.default_path.DEFAULT_PATH`, also imported by `dan.team.install`.
  The loop reads the team's `[v2] install_record` manifest value as that path when supplied, or the host default otherwise.
  The file is TOML: `[harness]` holds harness settings, `[branches]` holds the strings `develop`, `candidate` and
  `main`, `[mirror]` holds the string `remote`, the default mirror remote, and `[codex]` may hold `hooks_sha256`.
- It returns `{"exists": bool, "harness": {name: bool}, "harness_bin": {name: {"path": str, "version": str}},
  "branches": {"develop": str, "candidate": str, "main": str}, "mirror_remote": str, "codex_hooks_sha256": str | None}`. `exists` is False when there is no file, so a caller can print "codeteam install has not been run".
- `harness` always holds `claude_code` and `codex`, False when missing; other boolean keys pass through. A harness
  table with exactly non-blank `path` and `version` strings appears in `harness_bin` and sets that harness to True.
  A missing or blank branch reads as its own name; a missing or blank mirror remote reads `origin`.
- `codex_hooks_sha256` is the recorded `[codex] hooks_sha256` string, or `None` when the file, table or key is absent.
  When present it must be exactly 64 lowercase hexadecimal characters; an invalid value raises `ValueError` naming the file.
- A file that does not parse, a section that is not a table, or a value of the wrong type raises `ValueError` naming the file path.

### Team history through dan.wujiflow

The landing entry adds the checkout’s `lib` directory to the Python path and builds the history workflow
with `dan.program.wujiflow.workflow()`. The exec-loaded sections and host-bound readers see that object as
`codeteam_jj`. Workflow logic takes Git, checkout Git, Wuji, file and clock ports.

`history()` reads the selected manifest on each call. An empty or unset `CODETEAM_MANIFEST` or an absent
history key selects `"ccwuji"`. Unreadable manifests, invalid land tables and unsupported histories raise
`JjError`. The program resolves the executable through `dan.paths.wuji.ccwuji_binary`. The actor and minimum
version come from `dan.model.wuji`. The Wuji adapter supplies
`codeteam_ccwuji(args, cwd, *, actor=ACTOR, key=None, wait=True)` to landing sections.
It runs `ccwuji <args> --json --actor codeteam-land` (no `--actor` when `actor` is
None). A ccwuji answer with `ok` false raises `JjError` (its `answer` attribute, see `JjError`); output that is not a JSON object raises `JjError("ccwuji <first argument> exited <code>: <stderr>")`; a missing ccwuji
`JjError("ccwuji not found")`, a missing `cwd` `JjError("no folder at <cwd>")`. `wuji.require_version(cwd, *, wait=True)`
runs `ccwuji --version --json` (no `--actor`) and refuses a version below `MIN_VERSION` (1.3.1). The ZIT lock files live
in `<repo>/.git/` (`STATE_FOLDER`), or for a git worktree (whose `.git` is a file) in the main repository's common git folder.

- `add_zone_folder`: `"zone/<z>"` runs `ccwuji folder zone <z> <folder>` in `repo`, after `wuji.require_version`; any other
  single revision runs `git worktree add <folder> <revision>` in `repo`. `name`, `paths` and `lock` are not used. A list of zones raises `JjError` naming the
  function and saying "landing sets wait for Wuji G6/G7", before any process starts.
- `widen_folder`: decided by the folder's checked-out branch (`git branch --show-current`).
  - On `zone/<z>`: `ccwuji folder refresh <folder>` (sets the zone paths of ccwuji's config and brings the folder to the zone's
    tip). Returns the sparse paths gained; `paths` is not used.
  - On `req/<z>/<name>`: one `ccwuji need` per missing path.
  - Any other branch, or none: `JjError`.
- `sparse_list`: `git sparse-checkout list`.
- `remove_folder`: an exact identity or a named error, as below (SPEC v5.5 §29 step 2; ADR 0188).
- `resolve_revision` returns (change, commit): a Wuji change ID, or a unique prefix of one, names the squash at
  `refs/wuji/squash/*` (exactly one squash must match, else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`); `@-` reads as HEAD and `<rev>-` as `<rev>^`, and a bare `@` raises `JjError` before any git call; anything else goes to `git rev-parse`; change is
  the commit's `Wuji-Change-Id` trailer, or the commit ID when it has none; it never raises `Divergent`.
  `current_commit` answers the same way, for a change ID, a prefix or a commit ID only (anything else is a
  `ValueError`).
- `unchanged_since`: `ccwuji rereview`'s `same_patch`. `show`: `git show`; with `approved`, `ccwuji rereview`'s lines.
  `fix_diff`: `git diff`.
- `file_list`: `git ls-tree -r --name-only -z <rev>`; `filesets` given raise `JjError` before any process starts.
- `land`: takes a commit, a change ID or a unique prefix.
- `would_merge`: `ccwuji would-merge`; a conflict returns `MergeCheck(False, files)`.
- `squash_out`: the `Wuji-Change-Id` trailer of `refs/wuji/squash/<z>`, or None.
- `rework`: `ccwuji squash <z> --message=<text>` (one argument; same change ID); `lock` is passed on to `zit_lock`.
- `move_zones` and `fix_folder`: see their bullets below.

- Constants: `GIT = "/opt/homebrew/bin/git"`, `LOCK_NAME = "codeteam-folder-add.lock"`, `ZIT_LOCK_PREFIX = "codeteam-zit-"`,
  `SQUASH_PREFIX = "codeteam-squash-"`, `SQUASH_COMMIT_PREFIX = "codeteam-commit-"` (it must not start with
  `SQUASH_PREFIX`: the loop reads every `codeteam-squash-*` file of the state folder as a change-ID record).
- `JjError(Exception)`: every failure of a ccwuji or git call, and a refusal by a function below. It has an optional `answer` attribute
  (None unless set): ccwuji's answer, set when a ccwuji verb refuses and by `rework`'s nothing-to-squash.
- `setup_repo(repo, *, base, remote="origin", run=None, integration=None, zones=None, root_files=(), build_dirs=(), runs_ccjin=True) -> bool`:
  `integration` and `zones` (zone name to its list of paths) are both needed: when either is empty, `JjError("ccwuji init
  at <repo> needs integration and zones")` (naming the one missing) before any call. Otherwise `ccwuji_require_version` in
  `repo`, then `ccwuji init --origin <base> --integration <integration> --remote <remote> --zone <zone>=<path>,<path>...`
  (one `--zone` per entry of `zones`), one `--root-file` per entry of `root_files`, one `--build-dir` per entry of
  `build_dirs` (repo-relative build-output folders), `--require-land approval`, `--require-publish
  ccjin-proven|g7-passed|comments-only|g7-no-new-failure` (all four on every team, `PUBLISH_EVIDENCE`; on a Jin team G8 names one, in `_jin_evidence`:
  `g7-no-new-failure`, else `ccjin-proven` when Jin proved G7 on the tip, else `g7-passed` only from a `by-hand-g7`
  record on the tip that names the tool fault and its output file, with G7 not failed; land #42850, ADR 0173) and
  `--require-hotfix hotfix-tested` in `repo`; then `ccwuji guard install`, and `/.test-record*` is added once to the exclude file git names for `repo`. Returns True when ccwuji's outcome is `"written"`, False for
  `"already-done"`.
- `add_request_folder(repo, zone_folder, folder, name, zone, paths, *, run=None, lock=None, wait=True) -> None`: with `zone` a single
  revision (a str) runs `ccwuji_require_version` in `repo`, then
  `ccwuji folder request <zone without "zone/"> <name> <folder> --paths <path>...` in `repo` (the paths that fit one argv, after collapse); `zone_folder` and `lock` are
  not used. A list of
  revisions is not refused: its first is the zone, and each later one adds `--with <partner>` (its zone without `"zone/"`),
  in order, to the `ccwuji folder request` command; the folder is on ccwuji's branch `req/<zone>/<name>`.
  With a single zone (a str, or a list of one), paths are first collapsed against the zone's tree, read with one `git ls-tree -r --name-only -z <zone>` as given: a folder stands for its files when paths hold every file the tree has under it (the topmost such folder wins). A path under a folder paths list is dropped. A path the tree does not hold keeps its place. Root files never collapse, and order is stable. When that read fails, the paths go as given. With partners there is no read.
  Paths that do not fit one argv go in later batches, each added with its own `ccwuji need <path>` in `folder`. A need
  whose answer says "git could not be run" is run once more. If it fails the same way, `ccwuji folder remove <folder>
  --drop` runs in `repo` (the dropped tip is kept under `refs/wuji/dropped/`) and JjError is raised saying the folder was
  removed. If that remove fails too, the JjError says the folder is still there. Any other need failure raises JjError
  saying the folder was made and holds the paths before it. Each such JjError carries the failed need's `answer`. `wait`
  goes to `folder request` and every need.
- `fix_folder` (below, beside `fix_diff`) makes its folder through `add_request_folder`.
- `widen_folder(folder, paths, *, run=None) -> tuple[str, ...]`: adds to `folder`'s sparse set each of
  `paths` it lacks, never removing one. Its callers:
  `zit` (`cmd_zit.py`), `widen_request_folder`, and `widen_zone_folder` (all `bin/land_v55`;
  `widen_zone_folder` is called by `ensure_zone_folder`, `move_zones_onto` and `cmd_squash`). With no
  `require_version`, `git branch --show-current` in `folder` decides: on `zone/<z>`, `ccwuji folder refresh
  <folder>` in `folder` (`paths` is not used), returning the sparse paths (as `sparse_list` lists them) the folder holds
  after it that it did not before; on `req/...`, the paths still uncovered are found by `uncovered_paths` (below) from `sparse_list` and the request's record; each gets one
  `ccwuji need <path>` in `folder`, in order, with no `--actor`, and are returned; a folder whose sparse set holds `.` returns `()` on either branch and runs no `ccwuji need`; on any other branch, or none,
  `JjError("widen_folder: <folder> is on <branch or "no branch">, neither a zone nor a request folder")` before any ccwuji call.
- `uncovered_paths(tree, paths, have, recorded) -> list[str]` (`share/codeteam_jj_uncovered_paths.py`, reached as
  `codeteam_jj.uncovered_paths`): of `paths`, each stripped of surrounding whitespace and a trailing `/`, kept once each in
  first-seen order, those a widen must still hand `ccwuji need` for the folder at `tree`, whose sparse paths are `have`
  and whose request record holds `recorded`. A path is skipped when `have` holds `.` or the path itself. A path
  `recorded` holds, or that lies under a folder `recorded` holds, is skipped too when the folder already checks it out:
  a parent folder of it is in `have`, or it has no `/` and is a file in `tree` (the cone always checks out top-level
  files). A path `recorded` lacks is still handed on, since `ccwuji need` records it on the request.
- `widen_state(folder, *, ports) -> tuple[Path, dict | None] | None` (`lib/dan/zone/widen_request.py`): None when `folder` has no
  `.git` file reading `gitdir: <git dir>` (a relative git dir is taken from `folder`), is too shallow to have a team root at `folder.parents[2]`, or has no land record
  `<team root>/land/wo/<name>.json`. Else the folder's widen record path, `<git dir>/codeteam-widen.json` (a Wuji request folder's record)
  (`{"own_files": [sorted paths], "manifest": <sha256 of the manifest `CODETEAM_MANIFEST` names, or None>, "commit": <`git rev-parse HEAD`>}`,
  written by `widen_request` only after a widen that exits 0), and that record as it would be now (None when the land
  record, the own files or the commit id cannot be read). Own files include committed, changed and untracked paths.
  After a rebase, history starts at the merge base of HEAD and the zone branch, excluding partner histories.
  Joined requests, a missing merge base, a HEAD already in the zone and a partner merge keep the recorded boundary.
- `widen_needed(state, *, ports) -> bool` (`lib/dan/zone/widen_request.py`; reads no environment variable itself): False when
  `widen_state` is None; True when the record now is None, there is no readable widen record, or the record differs
  from the record now (own files, manifest or working-copy commit); else False.
- Seams (each defined in `share/codeteam_jj_<name>.py`, loaded by codeteam_jj like `fix_diff`; each runs one
  ccwuji call with actor codeteam-land unless said otherwise; a ccwuji refusal raises `JjError` with ccwuji's answer on `answer`):
  - `join(..., with_=())`: see `join` below; `with_` names the partners, one `--with` each.
  - `refresh_with(zone_folder, partners=(), *, run=None) -> (merge, ((zone, tip), ...))`: `ccwuji folder refresh <zone_folder>`
    with `--with <zone>` per partner, in order. Returns the merge commit the folder now sits on and each partner zone's tip in it,
    as ccwuji answers them; with no partners the folder goes back to its zone alone and the result is `(None, ())`. It takes no
    lock: the caller holds the zone's ZIT lock.
  - `release_folder(request_folder, *, run=None) -> str`: `ccwuji folder release <request_folder>`. Returns `"released"`
    when the folder was on its partners and now sits on its zone alone, `"not-on-partners"` when it was not on them.
  - `widen_for_run(folder, paths, *, run=None) -> tuple`: `ccwuji folder widen <folder> <path>...`. Records no need (never
    `ccwuji need`). Returns the sparse paths the checkout gained, in `sparse_list`'s order, `()` when none.
  - `narrow_folder(folder, *, run=None) -> tuple`: `ccwuji folder narrow <folder>`. Takes no paths; sets the checkout back
    to the paths the folder's record asks for (dropping what `widen_for_run` added) and returns the checkout after it, as ccwuji
    answers it in `paths`.
  - `fold_fix(repo, zone, request, *, message=None, run=None, lock=None) -> (Squash, zone_move | None)`:
    `ccwuji squash <zone without "zone/"> --fix <request>` in `repo` (with `--message=<message>` when given), under
    `zit_lock(repo, zone)`. The squash keeps its change ID and gets a new commit; `zone_move` is ccwuji's answer of how the zone
    moved, or None. The S-2 record and the commit record are written from ccwuji's answer, and not written when ccwuji refuses. A `zone-paused` refusal is settled through `ccwuji status` and `ccwuji resolve --actor codeteam-land` in `paused_folder` when every paused file is a receipt, then the verb runs again. Otherwise it raises `<refusal>; conflicted files: …`. If the settle fails, it raises `<refusal>; the receipts were not settled: ccwuji resolve left the zone paused in <folder>`.
  - `save_paths(folder, paths, sentence, *, run=None) -> tuple`: `ccwuji save <sentence> --path <path>...` in `folder`, with
    no `--actor`. `paths` are plain paths, never revsets. Returns `((path, change), ...)` from ccwuji's `saved` list, `()` when
    ccwuji answers `unchanged`. A refusal's answer carries `refused_paths`.
- `remove_folder(cwd, name=None, *, folder=None, zone=None, request=None) -> str` accepts exactly one identity: a positional request-folder name, a folder path, or both `zone` and `request`. A blank or whitespace-only name or request, or one containing `/`, is malformed; a zone must not be blank or whitespace-only but may contain `/`. Invalid combinations and malformed identities raise `ValueError` before listing worktrees. The name form matches request branches ending in `/<name>`; the zone and request form matches `refs/heads/req/<zone>/<request>` exactly; the folder form matches the resolved worktree path. It removes the one matching worktree with `ccwuji folder remove <path>` in `cwd` and returns its path. With none or more than one, it raises `JjError` and removes nothing. A caller whose own record already says the folder is gone treats the zero-match error as done; any other caller reports it. A Wuji request folder is a git worktree in cone sparse mode, where `git status` does not list files outside the cone.
- `zit_lock(repo, zone, *, lock=None)`: a context manager holding the zone's integration-test lock, a blocking
  exclusive `fcntl.flock` on `<repo>/.git/codeteam-zit-<zone>.lock` (for a git worktree, in the main repository's common git folder), the zone name percent-encoded
  (`urllib.parse.quote(zone, safe="")`, so `team/zone-a` gives `codeteam-zit-team%2Fzone-a.lock`). The coordinator
  holds it while the zone's integration tests run (G4); `join`, `squash`, `rework` and `withdraw` (share/codeteam_jj_withdraw.py) take it, so they wait while
  the coordinator holds it and never run at the same time as each other. `zone-tool clean` takes it too (`bin/zone-tool clean`, below). `move_zones` only tries it (a
  non-blocking flock on the same file; it never waits) and reports a zone whose lock is held as `"later"`. Empty `zone` raises `ValueError("a zone name is required")`; a `repo` with no `.git` folder (or a worktree whose common git folder git cannot name) raises
  `JjError("no git repository at <repo>")`. `lock` replaces the flock: a callable taking that path and
  returning a context manager. Runs no ccwuji or git command, except `git rev-parse --git-common-dir` for a worktree.
- `zit_try_lock(repo, zone, *, lock=None)`: a context manager holding the zone's ZIT lock (the same
  `<repo>/.git/codeteam-zit-<zone>.lock` file as `zit_lock`, the zone percent-encoded as there) only if it is free.
  With the default lock it never waits (a non-blocking `LOCK_EX | LOCK_NB` flock); when another holder has the lock it
  raises `JjError` naming the zone ("the ZIT lock of zone <zone> is held by another holder"). As `zit_lock`, empty
  `zone` raises `ValueError("a zone name is required")` and a `repo` with no `.git` folder raises
  `JjError("no git repository at <repo>")`, both before any lock is taken. `lock`, when given, replaces the
  non-blocking flock: a callable taking the lock file's path and returning a context manager that yields True when the
  lock is taken and False when another holder has it, as the default does. Defined in
  share/codeteam_jj_zit_try_lock.py, loaded by codeteam_jj like `fix_diff`.
- `JoinResult(status, conflicts, warning=None)`, `Squash(change_id, commit_id, conflicted)`, `MergeCheck(clean, paths)`: frozen
  dataclasses. `JoinResult.status` is `"joined"`, `"moved"` or `"conflicted"`; `conflicts` maps the conflicted
  commit's ID to a tuple of its conflicted paths.
- `join(repo, request_folder, request, zone, *, run=None, lock=None, source=None, with_=()) -> JoinResult`: G3. Raises `ValueError` for an empty `request` (`"a request revision is required"`) or `zone`, after which `request` is only checked non-empty; `source` is not used, so the
  call is the same with or without it. Under `zit_lock(repo, zone)`, `ccwuji join` in `request_folder`, with no `--actor`
  and one `--with <name>` per name in `with_`, in order. ccwuji's outcome `"rebased"` returns `"moved"`, any other ok outcome `"joined"`;
  ccwuji's conflicted answer returns `"conflicted"` with `{<commit>: (<files>...)}`, unless only ccjin receipt files conflicted: `settle_receipts` then takes the zone's version of each (as the zone holds it, `git show <zone>:<file>`) and the join answers `"moved"` with no conflicts; any other ccwuji refusal raises `JjError`. `settle_receipts(repo, folder, onto, *, run, actor=None)`: `actor` is passed to `ccwuji resolve`; a zone folder's resolve requires one, and join's passes none.
  After an ok answer (not the settled-receipts `"moved"`) the zone folder is reset to its HEAD under the same lock (`git reset -q --hard HEAD`, since ccwuji moves the zone's branch without updating the folder that has it checked out); a failed sync leaves the outcome standing and puts the error's text in `JoinResult.warning`.
  `"joined"` has already moved the zone, so a caller keeping SPEC v5.5 §17 step 3 has G1 passed in the `--with` request folder before it calls `join`; `"moved"` moves nothing on the zone. Defined in share/codeteam_jj_join.py, loaded by codeteam_jj like
  `fix_diff`.
- `squash(repo, zone_folder, origin, zone, message, *, run=None, lock=None) -> Squash`: Stage 4's squash
  with S-2 (team/settled.md). Raises `ValueError` for an empty `origin`,
  `zone` or `message`. Under `zit_lock(repo, zone)`,
  `ccwuji squash <zone without "zone/"> --message=<message>` in `repo` (ccwuji keeps the squash at
  `refs/wuji/squash/<zone without "zone/">`); `zone_folder` and `origin` are used only when ccwuji refuses with a conflict only on ccjin receipt files, which is settled on the zone as `origin` holds them (`_ccwuji_squash_settled`) before the squash is made again. A `zone-paused` refusal is settled through `ccwuji status` and `ccwuji resolve --actor codeteam-land` in `paused_folder` when every paused file is a receipt, then the verb runs again. Otherwise it raises `<refusal>; conflicted files: …`. If the settle fails, it raises `<refusal>; the receipts were not settled: ccwuji resolve left the zone paused in <folder>`. ccwuji's
  outcome `"nothing-to-squash"` raises `JjError("zone <zone> has nothing to squash since its origin")`; any ccwuji refusal
  raises `JjError`; neither writes a record. Otherwise it writes the S-2 record (`<repo>/.git/codeteam-squash-<zone>`,
  `.git` being the state folder) and the commit record from ccwuji's `change_id` and `commit`, and returns
  `Squash(<ccwuji's change_id>, <ccwuji's commit>, False)`.
  The commit record: `<state folder>/codeteam-commit-<zone>` (`SQUASH_COMMIT_PREFIX`; the zone name percent-encoded as
  for the lock) holds `<change_id> <commit_id>` and a newline, written atomically (`_record_commit`,
  share/codeteam_jj_record_commit.py, through `_write_record`, share/codeteam_jj_write_record.py: a temp file whose name starts with `.` in the same folder, then `os.replace`). It
  is written by `squash`, `rework` (the S-2 record is never rewritten) and `fold_fix`; `codeteam_jj.withdraw` clears it
  with the S-2 record.
- `squash_out(repo, zone_folder, origin, zone, *, run=None) -> str | None`: whether the zone has a squash
  out, and which (S-2, team/settled.md). `zone` is the zone bookmark name, the
  same string given to `squash`, `rework` and `withdraw` (codeteam-land passes `zone/<zone>`). Raises
  `ValueError("an origin revision is required")` for an empty `origin` and `ValueError("a zone name is required")` for
  an empty `zone`. Runs `git for-each-ref` of
  `refs/wuji/squash/<zone without "zone/">` in `repo`, returning that commit's `Wuji-Change-Id` trailer, or None
  when the ref lists nothing; `zone_folder` and `origin` are not used (`origin` only checked non-empty). It never raises `Divergent`. Takes no lock: a caller that acts on the answer holds `zit_lock(repo, zone)`
  across the check and the act, and then passes `lock=lambda path: nullcontext()` to `squash`, `rework` or `withdraw`, since the
  flock is not re-entrant.
- `squash_recorded(repo, zone) -> str | None` (share/codeteam_jj_squash_recorded.py): the change ID in the zone's S-2 squash
  record, the one `squash` writes. Unlike `squash_out`, it answers while the squash is out and after it has published; None for no
  record, a blank one, or after a withdraw has cleared it. `zone` is the zone bookmark name, as for `squash_out`. Reads only the
  record file `codeteam-squash-<zone>` (percent-encoded as for the lock) in `.git` (not refs/wuji/squash): no ccwuji call and no lock; for a git worktree it first runs one `git rev-parse` to find the common git folder.
- `withdraw(repo, zone_folder, origin, zone, *, run=None, lock=None, keep=None) -> Squash`
  (share/codeteam_jj_withdraw.py): takes the zone's squash back out of review (S-25). After the
  `ValueError`s for an empty `origin` or `zone`: under `zit_lock(repo, zone)`, `git rev-parse
  refs/wuji/squash/<zone without "zone/">` in `repo` (failing: `JjError("zone <zone> has no squash to withdraw")`),
  `keep(<that commit>)` when given, then `ccwuji withdraw <zone
  without "zone/">` in `repo`, after which it clears the S-2 and commit records. Returns `Squash(<ccwuji's
  change_id>, <that commit>, False)`; `zone_folder` is not
  used and `origin` only checked non-empty.
- `show(cwd, change_id, *, approved=None, run=None) -> str`: G5's read. Empty
  `change_id` raises `ValueError` before any call. The change's commit is `resolve_revision`'s; then `git show <commit>`, or with `approved` (the commit ID Kong approved)
  the lines of `ccwuji rereview <approved> <commit>` joined by newlines: only what changed since.
- `unchanged_since(cwd, change_id, approved, *, run=None) -> bool`: the S-3 test (team/settled.md). True when
  `ccwuji rereview <approved> <commit>` answers `same_patch`, so a squash
  moved by a rebase with no change in content keeps its approval. Empty `change_id` or `approved` raises
  `ValueError` before any call. For `land-change` and `approve` it is the first of two keeps; the second is the
  approval's recorded fix (`kept_approval`; see "The approval and its recorded fix" under bin/codeteam-land).
  `land-change` also uses it from an approval's `reviewed` commit to hold the landing while Kong's fix is not folded.
- `fix_diff(cwd, reviewed, fix, *, run=None) -> str`: the text of Kong's fix before he folds it: `git diff <reviewed> <fix's commit>`, with the commit from `resolve_revision`'s read. Empty `reviewed` or `fix` raises `ValueError("a reviewed commit and a fix revision are
  required")` before any call. Defined in share/codeteam_jj_fix_diff.py, loaded by codeteam_jj like `sparse_list`.
- `file_list(repo, rev, *, run=None, filesets=()) -> list[str]`: the paths revision `rev` holds, each as the
  revision writes it, in the order `git ls-tree -r --name-only -z <rev>` lists them (run in `repo`; with `-z` git does not quote unusual paths), with empty entries dropped. Reads the revision, not the
  folder. `filesets` given
  raise `JjError("file_list <rev> with filesets <filesets>: ccwuji has no fileset read")` before any process starts. A
  failing git raises `JjError`. Defined in share/codeteam_jj_file_list.py, loaded by codeteam_jj like `fix_diff`.
- `current_commit(repo, revision, *, run=None, retry="fix-folder") -> tuple[str, str]`: the full change ID
  `revision` names and that change's commit, as `(change, commit)`. `revision` is a change ID or a
  prefix of one (letters k-z only) or a commit ID (hex only); anything else, the empty string included, raises
  `ValueError` before any call. It
  answers as `resolve_revision` does (`_ccwuji_commit`): a change ID or
  prefix must match exactly one squash at `refs/wuji/squash/*`, else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`, and it never raises `Divergent`, so `retry` is not used. It rewrites
  no change and no folder.
  Defined in share/codeteam_jj_current_commit.py, loaded by codeteam_jj like `fix_diff`.
- `fix_folder(repo, parent, revision, paths, *, run=None, lock=None) -> tuple[str, str, Path, str]`: Kong's
  fix folder, made as a request folder is, on the zone whose squash carries the change `revision` names, returned as
  `(change, commit, folder, name)` with the full change ID, `name` `fix-<first 12 letters of the change>` and
  `folder` `<parent>/<name>`. It resolves `revision` with `current_commit`, whose
  refusals pass through; an existing `folder` then raises `JjError` naming it; none of them adds anything.
  The folder is a ccwuji request folder of the zone whose squash carries the change (a refusal unless exactly one does),
  on that zone's tip, the returned commit is the folder's HEAD, and `lock` is not used; `remove_folder` removes it
  (`ccwuji folder remove`; it runs no `ccwuji save`), and `rework` folds the fix back, which `unchanged_since` reads
  by `ccwuji rereview` and `show` by `git show` (`ccwuji rereview`'s lines given `approved`). Defined in
  share/codeteam_jj_fix_folder.py, loaded by codeteam_jj like `fix_diff`.
- `resolve_revision(cwd, revision, *, run=None) -> tuple[str, str]`: a revision's full change ID and current
  commit ID. Empty `revision` raises `ValueError("a revision is required")` before any call. It runs no `require_version`
  (`_ccwuji_commit`): a change ID or prefix must match exactly one squash at `refs/wuji/squash/*`, else `JjError("change
  <prefix> names <n> squashes at refs/wuji/squash/, not one")`.
- `commit_of(repo, revision, *, run=None) -> str`: the full commit ID `revision` names in `repo`, or `""` when git names no single commit (unknown, ambiguous, or `repo` not a repository). A bare `@` is `""` without running git (git would read it as HEAD). Otherwise one `git rev-parse --verify -q <revision>^{commit}` in `repo`, its stripped stdout on exit 0; `run`, when given, stands in for `subprocess.run`. `FileNotFoundError` (git missing, or `repo` not a folder) comes from that call. Defined in share/codeteam_commit_of.py (`import codeteam_commit_of`).
- `put_folder_on(folder, revision, *, run=None) -> None`: brings a zone folder to its own zone's tip. Empty `revision` raises `ValueError("a revision is required")` before any call. Takes no lock.
- `would_merge(cwd, integration, squash, message, *, run=None, partners=()) -> MergeCheck`: whether the squash, with each
  partner in order, would merge onto integration (G5, SPEC v5.5 §7.3). Empty `integration`, `squash` or `message` raises `ValueError` before any call. Runs
  `ccwuji would-merge <squash> --with <partner>...` in `cwd`; no branch moves, and `integration` and `message` are not used. Returns `MergeCheck(True, ())`, or
  `MergeCheck(False, <paths>)` on ccwuji's `conflict` refusal; any other refusal raises `JjError`.
- `rework(repo, zone_folder, origin, zone, *, run=None, lock=None, message=None) -> Squash`: remakes the zone's
  squash from the zone's tip (§7.4, S-2) and, given a `message`, uses it as the squash's text; with none, the text of the current squash (its paragraphs
  before ccwuji's request lines and trailers).
  Raises `ValueError("an origin revision is required")` for an empty `origin`, `ValueError("a zone name is
  required")` for an empty `zone`, and `ValueError("a rework message must not be empty")` for a `message` that is empty
  or only whitespace, before any call. Under `zit_lock(repo, zone)`: a zone with no `refs/wuji/squash/<zone without "zone/">` raises `JjError("zone <zone> has no squash to rework")`; then
  `ccwuji squash <zone without "zone/"> --message=<text>` in `repo` as `squash` runs it (same change ID, new commit when the zone or the text
  changed; `zone_folder` and `origin` are used only to settle a conflict on receipt files only, as `squash` does; a `zone-paused` refusal is settled as `squash` settles it).
  ccwuji's nothing-to-squash answer raises `JjError("zone <zone> has nothing to squash since its origin")` with that
  answer on its `answer` and no record written; otherwise the commit record is written from ccwuji's `change_id` and `commit`, and the S-2 record is not rewritten. Returns
  `Squash` with the same change ID, never conflicted, so a new approval is needed whenever the commit ID changed. `FoldersOpen` and `Divergent` are not raised.
- `Landing(landed, position, conflicts, resolved, settled=())`: a frozen dataclass. `landed: bool`; `position: str | None`, the
  integration branch's commit ID after a landing, else None; `conflicts: tuple`, the paths left conflicted;
  `resolved: tuple`, always `()`: ccwuji's answer names no paths it resolved; `settled: tuple`, the receipt files ccwuji's land settled (its answer's `settled`, ccwuji 0.9.3), `()` on a conflict or when the answer has none.
- `land(repo, cwd, integration, squash, message, *, run=None) -> Landing`: lands the squash on integration
  (G6, §8.1, §14.2). Empty `integration`, `squash` or `message` raises `ValueError` (`"an integration revision is
  required"`, `"a squash revision is required"`, `"a merge message is required"`) before any call. `squash` is resolved to a commit by `_ccwuji_commit` (a commit, a Wuji change ID, or a unique prefix
  of one, which names its squash at `refs/wuji/squash/*`; else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`). Then `git rev-parse --verify refs/heads/<integration>^{commit}` in `cwd`; a failed read raises
  `JjError("integration <integration> could not be read, so nothing was landed: <git's error>")` and nothing lands. Then `ccwuji land <commit>` in `cwd` (only the integrator runs this step);
  `repo` is not used and `message` is only checked non-empty. Success returns `Landing(True, <ccwuji's integration commit>, (), (), <ccwuji's settled files>)`; ccwuji's
  outcome `"conflict"` returns `Landing(False, None, <ccwuji's files>, ())` and nothing lands; any other ccwuji refusal raises
  `JjError`, with ccwuji's answer on `answer` and its text ending, from a second read of `refs/heads/<integration>`, in
  `"; integration did not move (still at <before>)"`, `"; integration moved from <before> to <after>"`, or
  `"; integration's position is unknown (was <before>): <git's error>"` (with no evidence key in the repo config, ccwuji refuses with exit 3, "no evidence rule is set").
- `reset_integration(cwd, integration, origin, *, run=None) -> str`: puts integration back on origin after
  a failed landing (G7, §8.3). Empty `integration` or `origin` raises `ValueError` before any call. Runs
  `git rev-parse <origin>` in `cwd` first; when origin does not resolve, `JjError("origin <origin> does not resolve, so nothing was backed out: <git's error>")` and no back-out.
  Then `ccwuji back-out` in `cwd`; when it fails, `JjError("<ccwuji's error>; integration is at <commit>")` from
  `git rev-parse --verify refs/heads/<integration>`, or ending `"; integration's position could not be read: <git's error>"`, with ccwuji's answer on `answer`.
  On success, returns ccwuji's integration commit when it equals origin's, else `JjError("ccwuji back-out left integration at <position>, not at <origin> (<commit>)")`.
  `integration` is used for the empty check and the position read after a failed back-out.
- `PublishRefused(JjError)`: the base was not where the caller expected. Attributes `base`, `expected` and
  `position`; message `"base <base> is at <position>, not <expected>; nothing moved"`.
- `FoldersOpen(JjError)`: defined for callers outside this module (`codeteam_jj_folders_open.py`); no function on this page raises it. Attribute `folders`, a tuple of the open folders' workspace names; message
  `"zone <zone> has folders open on the commits it would rewrite: <name>, <name>; it waits until they have joined and zit has passed"`.
  A caller that catches `JjError` catches it too.
- `Divergent(JjError)`: defined in share/codeteam_jj_divergent.py, which codeteam_jj loads at import
  as `codeteam_jj._divergent`; `codeteam_jj.Divergent` is the same class. No function on this page raises it: `rework`, `move_zones`, `current_commit` and `squash_out` never do. `Divergent(change_id, commits, retry="squash", safe=None)`;
  attributes `change_id`, `commits`, a tuple of the commit IDs, `retry`, the command the message tells
  the operator to run again, and `safe`, the commit ID safe to drop or None. A caller that catches `JjError` catches it too.
- `publish(cwd, base, integration, expected, *, run=None) -> str`: moves the base branch to integration
  (G8, §8.4, S-1). `expected` is the full commit ID the caller last recorded for the base. Empty `base`,
  `integration` or `expected` raises `ValueError` before any call. Runs `git rev-parse <base>` in `cwd` (`PublishRefused` before any write when that is
  not `expected`); `ccwuji publish` in `cwd` (only the integrator runs this step; it refuses with exit 3, "no evidence rule is set", when the repo config has no evidence key), which pushes the base to origin, then moves the local base onto integration (moot fact a0747280, SPEC v5.5 §8 step 4): plain `ccwuji publish` applies today, as for a `develop` base with a Backporter; a team whose published branch is itself the gated one, such as codeteam-jj, is to get `ccwuji publish --no-push` when its turn to switch comes; then `git rev-parse <integration>` and `git rev-parse <base>` again
  (`PublishRefused` when the base is not at integration's commit). Returns integration's commit.
- `ZoneMove(status, conflicts, squash, squash_commit, error)`: a frozen dataclass, one zone's result of
  `move_zones`. `status` is `"moved"`; `"later"` (the zone's ZIT lock is held, or ccwuji or a rereview answered busy: nothing ran for it, it moves at a later
  call); `"conflicted"` (ccwuji left the zone in place: its
  replay conflicts; a zone ccwuji found already paused in its folder is `"conflicted"` with `conflicts` `{}`; its files are in `ccwuji status` there); `"refused"` (ccwuji's after-publish refused with exit 3, for a reason other than a busy op-log or a held lock, and did not move the zone, `error` carrying ccwuji's text; or `move_zones` refused the zone itself before calling ccwuji, `error` carrying its own text, as for a free zone whose squash origin already holds when no published zone is named); or `"failed"` (a `JjError` in
  this zone; the next zones still run). (`"requests"` is no longer answered.) `conflicts` maps the commit whose replay conflicts to its files (`"conflicted"`), or the old squash commit to the files ccwuji names (`"moved"` with `squash` `"conflicted"`); a `"failed"` zone keeps either when ccwuji stopped its folder; empty otherwise. `squash` is None (no squash out: none, or it is on origin or gone; also a zone left in place, or answered current with its squash still out and left alone, its approval standing), `"unchanged"` (S-3 holds: the caller
  re-records the approval against `squash_commit`), `"changed"` (the interdiff is not empty: Kong reviews it
  unless `kept_approval` keeps the approval, which it does when the only change since the commit he reviewed is his
  recorded fix),
  `"conflicted"` (the re-squash conflicted: back to the zone) or `"pending"` (a squash is out but no
  approved commit was given for the zone). `squash_commit` is the squash's commit ID after the move, or None.
  `error` is the `JjError` text when `status` is `"failed"` (when reading a squash out failed, prefixed
  `zone <zone>: reading squash refs/wuji/squash/<zone>: `, `zone <zone>: reading whether origin holds squash <commit>: ` or `zone <zone>: reading the parent of squash
  <commit>: `, ADR 0287), ccwuji's refusal text when it is `"refused"`, and the
  re-squash's refusal when the zone is `"moved"` but its squash could not be remade, so it stays `"pending"` at the
  squash already out; else None. One such refusal is a zone commit holding both a carried and a held-back
  `Wuji-Request`, which `squash --without` cannot split: the text names both (`<zone>: a zone commit holds carried
  and held-back requests: <names>`). The zone did move, so it is never `"refused"`. The landing prints it as
  `moved; the squash is pending: <error>`, and the coordinator settles the commit (ADR 0242).
- `move_zones(repo, origin, folders, *, approved=None, run=None, try_lock=None, published=None, closed=None) -> dict`: moves every zone
  onto origin after a publish (§9.2, §9.3, S-2, S-3). `folders` maps each zone name to its folder; `approved` maps a
  zone name to the commit ID Kong approved for its pending squash; `published` is optional (the zone the landing published, as `zone/<z>`; None or `""` means the
  landing published no zone, and every free zone is a `--move`; ADR 0239). A caller whose landing published a zone
  names it, also when that zone's squash is already on origin (land's `owed_published`), since such a zone is otherwise
  moved as an unpublished one. With no published zone named, a free zone whose squash origin already holds is left
  out of the call and answered `"refused"`, with `zone <z>'s squash <c> is on origin: name it as the published zone`,
  since ccwuji refuses a whole after-publish that would `--move` it; the other zones move, and it moves when a caller
  names it. A busy answer still leaves every zone `"later"`, that one included (Coord-shared #50603, f56e9dd27;
  ADR 0250). If reading the squash ref, whether origin holds a squash or its parent fails, that zone is `"failed"` with the zone,
  ref or squash commit, read and error named; its branch and squash ref stay put and other zones still move. A missing squash ref is not a read failure. That failure remains
  `"failed"` even when after-publish answers busy. `ccwuji after-publish [<published>] --move <unpublished>...` moves the published zone and the unpublished zones of `folders` whose ZIT locks are free, all those locks held across the call; `closed` is not used (`ccwuji after-publish` takes no folder argument). Raises `ValueError("an origin revision is required")` for an empty `origin`,
  `ValueError("a zone name is required")` for an empty zone name. A zone answered moved or current is `"moved"`, one left in place is `"conflicted"` (its squash as it is; a zone ccwuji found already paused in its folder is `"conflicted"` with `conflicts` `{}`, its files in `ccwuji status` there), a
  zone ccwuji did not move is `"failed"` with `ccwuji after-publish did not move zone <z>` (ccwuji's refusal appended when ccwuji
  refused), or `"refused"` instead of `"failed"`, with the same text, when ccwuji's after-publish answered with a refusal (exit 3) that is neither busy nor a held lock, a zone whose folder ccwuji refused or failed is `"failed"` with ccwuji's refusal text, and while the published
  zone's ZIT lock is held every zone is `"later"` and ccwuji does not run. A zone answered moved whose squash is out
  (`refs/wuji/squash/<z>` not in origin) is re-squashed with `rework` (same change ID and message text, the commit record written; `squash` `"pending"` without an
  approved commit, else `"unchanged"` or `"changed"` by `ccwuji rereview`'s same_patch, `"conflicted"` when the re-squash
  conflicts, None when ccwuji has nothing to squash); a zone answered current is re-squashed the same way
  only when its squash's parent (refs/wuji/squash/<z>^) is not origin's commit, else its squash is left alone
  (`squash` None though the squash is still out: one made on origin's commit keeps its approval), and a current zone whose squash has an approval for another commit gets only `ccwuji rereview` of the approved commit against it. Nothing waits: when `after-publish` answers busy every zone without a prior squash-read failure is `"later"`, and a busy rereview
  leaves its zone `"later"`. An `after-publish` that fails because a request folder it walked has vanished is called again once at once; a second such failure
  leaves each zone in the call `"failed"` with ccwuji's error, which names the folder. Returns a dict of zone name to `ZoneMove`, in
  `folders` order.

A git call (`_git`) runs `[GIT, ...]` as `run(argv, cwd=str(cwd), env=dict(os.environ), capture_output=True, text=True, stdin=subprocess.DEVNULL)`; `run` defaults to
`subprocess.run` looked up at call time. Errors, all `JjError`: a
missing git gives `"/opt/homebrew/bin/git not found"`; a missing `cwd` folder gives `"no folder at <cwd>"`; a non-zero exit gives
`"git <first two args> exited <code>: <stderr>"` (stderr stripped). `_git` runs `rev-parse`, `for-each-ref`, `log`, `show`, `diff`, `branch --show-current`,
`worktree add`, `worktree list --porcelain`, `ls-tree`, `rev-list` and `sparse-checkout list`, with the same keyword arguments, `env` and errors.

### bin/land_v55/cmd_squash_withdraw.py: withdrawing a squash (settled S-25)

- codeteam-land's `squash-withdraw` passes a `keep` that, in one hold of the approvals lock (`approvals_lock`), refuses
  (exit 5) a commit already on the base branch (`commit_on_base`) or saves the withdrawal record, then writes
  `refs/archive/squash/<change ID>` (`git update-ref`), so the squash's commit is kept before `ccwuji withdraw` deletes the squash's own ref
  (the withdrawn commit stays reachable under that ref). A failed update-ref exits 1 with `squash-withdraw <zone>: could
  not keep <commit> as <ref>: <git stderr>; nothing is withdrawn: <change ID> is still out and its review stands;
  withdraw again`, removing the withdrawal record and leaving the squash out and its approval; a rerun finishes.
- A docs-request squash withdrawal takes the orc ZIT lock and refuses while that change is on integration waiting for its verdict. It keeps the squash before invoking Wuji's withdrawal for that request workspace; on a failure after keeping it, it settles the withdrawal against the squash ref before propagating the error.

### bin/land_v55/seed_folder.py: a Ting index for v5.5's folders (S-59)

- `seed_folder(team, folder, wait=True) -> None`: gives a folder a Ting index where `ccting` is installed, and does
  nothing otherwise. Best effort, never raises.
- `integration_folder` (`bin/land_v55/integration_folder.py`) seeds `<root>/jj-integration` on every call, without
  waiting: all three of its callers hold the landing lock (`team.dir/lock`) and no ZIT lock. Every
  call first runs `ensure_ccwuji_repo` (`bin/land_v55/ensure_ccwuji_repo.py`; a no-op once `ccwuji-setup.json` is written). The folder is made on first use as a git worktree on the integration branch.
- Once `setup_repo` has returned, `ensure_ccwuji_repo` unsets codeteam's config hook (`hook.codeteam-land.event` and
  `.command`), so Wuji's guard is the one guard; the guard script file stays. A key already unset is fine; any other failure
  stops the setup, naming the key, with no marker.
- `folder_lock_path(team)` (`bin/land_v55/folder_lock_path.py`): the library's folder lock in the repository's `.git` (the common git folder for a worktree); `ensure_zone_folder` takes it.
- `ensure_zone_folder` (`bin/land_v55/ensure_zone_folder.py`) seeds `<root>/zwt/<zone>` on every call, after its
  folder lock is released and after prepare, with the wait: its caller, v5.5's `wo-cut`, holds no lock. An existing
  zone folder is first widened to the zone's paths, its deps', root_files and the `conftest.py` files above them (`widen_zone_folder`) under that folder lock, with the zone's
  ZIT lock tried without waiting (held: no widen); best effort, a failure is one stderr line and the cut goes on. With `wait=True` (`wo_cut_folder` and, for `zit`, `existing_zone_folder` pass it; the other callers use the default `wait=False`), an add or widen that ccwuji refuses because its folders lock is held is retried every 2 s with no deadline (`ccwuji_folder_retry`) instead of failing the add or printing `not widened`. Then,
  on every call, made folder or reused, and after that lock is released and before prepare, the manifest's
  `[root_links]` are put beside the folder (in `<root>/zwt/`); a link that already exists is kept, and a target's
  `{root}`, `{home}` and `~` expand as v1's `Team.expand` (`bin/land_v55/session/manifest/_TeamPaths.py`) does.
- Both seed on every use, not only on creation, so a folder made without an index gets one the next time it is
  used. `wo-cut`'s git path keeps its own seed in `bin/codeteam-land`.

### bin/codeteam-land prepare: [land] prepare in v5.5's folders

- `prepare(team, tree) -> None` (`bin/codeteam-land`) does nothing without `[land] prepare`. Otherwise it hashes
  `<tree>/<[land] prepare_key>` (default `package-lock.json`; `none` when the file is absent) and, when the digest
  differs from the mark `codeteam-prepared`, runs the command (shell, cwd the tree, the team's environment), then
  writes the digest to the mark. The mark lives in the tree's git dir (`rev-parse --path-format=absolute --git-dir`). An exclusive lock on `codeteam-prepare.lock` beside the mark covers the check, the run and the
  write, so two cuts never run it in one folder at once. A failed command exits 1 with
  `prepare failed in <tree>: <last 500 characters of its output>` and writes no mark.
- `ensure_zone_folder` runs prepare in `<root>/zwt/<zone>` on every call, after its folder lock is released and
  before the Time Machine mark and the seed: once when the folder is made, again whenever the prepare_key file has
  changed. A failure refuses the cut before its record is written.
- `wo_cut_folder` (v5.5's `wo-cut`) calls `clone_build_output` (`bin/land_v55/clone_build_output.py`) in the new
  request folder after the add, then runs prepare there, before the Time Machine mark. `clone_build_output` clones
  the zone folder's `DerivedData` and `cargo-target` (those that are folders there and absent in the request folder)
  with `clonefile(2)`, so build output takes no new space until written. Where the volume cannot clone, or a
  clone fails, the failed clone is removed and the folder starts without it. When at least one clone succeeds, each
  file in the request folder that is byte-identical to the same file in the zone folder then takes the zone folder's
  mtime (`source_mtimes`, `share/codeteam_source_mtimes.py`), so the cloned build output is not older than the
  unchanged sources, and cargo, where the zone folder's build is current, does not rebuild unchanged crates. Files
  under `.git`, `cargo-target`, `target`, `DerivedData`, `.build` and `node_modules` keep their own mtimes,
  and files that differ keep their checkout mtime. A failed prepare exits 1 with the
  record and folder left in place. `folder-remove <wo>` on a folder with uncommitted changes is refused (exit 5,
  nothing saved or discarded). `--force` saves them to a diff under `discarded/` and removes the folder when the
  request's work joined and is contained on the published base; a joined record without that published evidence is refused (exit 1) unless `--drop` is given. When it never joined, `--force` alone is refused (exit 1) and `--force --drop --reason
  <why>` saves them and removes the folder, keeping the branch's tip under `refs/wuji/dropped/`. `folder-remove
  <wo>` with no live record also removes
  the folder of a retired record (`<wo>.retired.json`) not yet removed, and records `removed_by` and `folder_removed`
  in it. A folder with no `.git` entry goes to folder-remove's gone-workspace
  route, with or without `--force`. It is deleted only when its top level holds just generated entries: `.pytest_cache`,
  `__pycache__`, `.codegraph`, a folder of the build output `make zone-clean` removes (the `CLEAN_DIRS` words in
  `zone/zone.mk`), or `.test-record*` files; a live record then moves to `<wo>.retired.json` with `removed_by` "folder-remove". Otherwise the
  folder is kept, and the live record becomes `<wo>.retired.json` with `retired` and `retired_reason` and no
  `removed_by`. A file counts as unique when its git mode (regular 100644, executable 100755 or symlink 120000) or its
  content differs from the request tip; one equal in both is not (ADR 0280). Landing runs on macOS and Linux only, so
  the executable bit is read as those systems read it. It dies, changing nothing, for a folder outside `wo/`, or when the guard
  file cannot be read.
  - **The clean before a removal, and its exits** (`folders/clean_folder.py`, `folders/remove.py`; vmnkkuot#152,
    #153 and #162; ADR 0273). Every removal of a request folder runs one `make clean` in it, just before the call
    that removes it. That covers `folder-remove` and the close of SPEC v5.5 §5 step 6, in whichever command runs it,
    join included. It runs after `--force` has saved unsaved work, and only in a real directory. A failed clean
    never stops the removal (Bob's 12-24 completion clean, SPEC v5.5 §29).
    - Removed, clean passed: the command's own exit (0).
    - Removed, clean failed: it prints `<wo>: removed; make clean exited N` with make's output on the next line, and
      exits 8 (removed, but its make clean failed). The folder is gone, so nothing is kept.
    - Not removed: when a clean failed it prints `<wo>: kept; make clean exited N` with make's output, and the exit
      is the failed removal's. A close whose removal fails still stands: it prints `kept <wo>: <tree> is still
      there; folder-remove <wo> removes it` and exits 6 (closed, folder kept), as SPEC v5.5 §5 step 4 says.
    - The hourly sweep (finish_ended_folders) prints nothing for an exit 8, since the folder is gone and nothing is
      kept. It prints `kept WO: join exit N` for every other non-zero exit.
  - **An orphan** (land #43388, Orc-Dan #43153; ADR 0182) is a folder whose `.git` names a git dir that is gone. Its
    guard file went with that git dir, so there is nothing left to read. The removal hold reads it as git's "not a
    git repository" case and finds none, and the removal does not die for it.
  - An orphan is removed only when two things hold:
    - every commit of its branch is carried, patch-equal on `zone/<zone>`, on a live request branch or under
      `refs/wuji/dropped/`, and the record names where each one is;
    - nothing in it is unsaved.
  - Unsaved files are refused, and the refusal names them. With no git dir, no diff can be made to save them under
    `discarded/`. So `--force` and `--drop` change nothing for an orphan.
  - A commit that landed only inside a squash is not patch-equal to that squash. Its orphan is refused, and is left
    for a person.
  - The removal sends Orc-Dan one NOTE naming the folder and saying that its review findings could not be read.
- Not run by `widen_request_folder` (zone-tool runs folder-widen through `widen_request`, whose own rules decide) or `integration_folder`.
  `wo-cut`'s git path calls prepare as before.

### bin/codeteam-land folder-widen: a v5.5 request folder widened on use

- **`codeteam-land <m> folder-widen <wo> --tree <path> [--check]`** (`bin/land_v55/cmd_folder_widen.py`) exits 0 with no
  output for a team that is not `[land] v55` or a `<wo>` with no record, and exits 2 with one line
  when the record has no `workspace` or its `tree` does not resolve to `<path>`. Otherwise it calls `widen_request_folder` and prints
  `<wo>: folder widened: <path>, ...` when paths were added or, when none are added,
  `<wo>: nothing to widen: checked <n> paths (...)`; a `JjError`, without `--check`, is `folder-widen <wo>: <error>` on stderr,
  exit 1. It makes no `land/` folders and takes no land lock (the folder is its lead's own, and the widen only adds). A busy ccwuji folders lock is waited for, with no deadline, one stderr line `folder-widen <wo>: waiting for ccwuji's folders lock: <lines>`; other failures exit 1 as before.
  With `--check` it writes nothing to the request folder or its record: it computes the same target as the widen
  (`request_folder_target`, `bin/land_v55/request_folder_target.py`, which `widen_request_folder` also calls) and compares it with the
  folder's sparse set, stripped and ordered as the widen's comparison is. It exits 0 when nothing is missing, or when the sparse set holds `.`
  (`<wo>: nothing missing: checked <n> paths`), 1 when paths are missing (`<wo>: paths missing: a, b` on stdout), 2 on the argument
  refusals above, 3 when it could not check (a `JjError`, a `ValueError` or an OS error; `folder-widen <wo>: <error>` on stderr) and 5 on
  a refusal in the target read.
- **`widen_request_folder(team, rec) -> tuple[str, ...]`** (`bin/land_v55/widen_request_folder.py`) widens
  `rec["tree"]` to `request_folder_target(team, rec)` and returns the sparse paths the folder holds after the widen that it did not before, in `sparse_list`'s order. `request_folder_target` is `zone_folder_paths(team, rec["zone"], own, at=<the folder's HEAD commit>)`, where `own` is the record's `cut_paths` (the zone's owns when None) plus its `paths`, and a record without `cut_paths` (cut before it was kept) gives its `paths` alone, kept to the paths that commit has (`.`, its files and their parent folders), so neither the widen nor `--check` asks `ccwuji need` for a path gone from the repo, or lists it as missing, then `generated_targets(team, rec)`. `zone_folder_paths` gives, for an orc folder with no own paths or with "." among them, `.`, else `own` (the zone's paths when empty) and, for a non-orc zone given own paths, the zone's owned test paths (owns entries with a tests path part), its
  current deps' paths, root_files and, on a ccjin team, the lane's `jin.toml` (`<lane path>/jin.toml`; none for a lane at the root, and only when the commit tracks it), with globs expanded, then every `conftest.py` the commit tracks from the root down to each path's parent folder; it dies when nothing matches. So a request
  folder gains the zone's owned test paths, root_files and deps entries and any file matching `cut_paths` or the zone's owns that joined since its cut, the `conftest.py` files above its paths, and the generated files its changed inputs give: `generated_targets`
  (`bin/land_v55/generated_targets.py`) lists the repo files outside its paths that a changed input of the manifest's
  `[land] generated` table makes, past the zone's walls and not owned by the orchestrator (SPEC v5.5 §18 item 2). While ccwuji refuses the widen because its folders lock is held, it retries every 2 s with no deadline (`ccwuji_folder_retry`), and the paths returned are all those added across the tries. When the widened paths differ from `rec["paths"]`,
  the record takes them and is saved after the widen returns; a failed widen saves nothing.
- **`widen_zone_folder(team, zone, folder, *, held=False, paths=None, raise_errors=False, wait=False) -> None`** (`bin/land_v55/widen_zone_folder.py`) widens
  `folder` to `zone_folder_paths(team, zone)` read at `zone/<zone>`'s commit, best effort: it only adds paths, so a `JjError` prints `zone folder <zone> not widened: <error>` and a refusal
  of `zone_folder_paths` (the zone's paths match nothing) prints `zone folder <zone> not widened`, both on stderr, and
  the caller goes on. With `held=False` it only tries the zone's ZIT lock and skips the widen silently when it is held
  (zit widens when it starts); with `held=True` the caller already holds that lock and none is taken. `paths` are zone folder paths the caller already walked, used as given. `raise_errors=True` lets a `JjError` propagate (after the ZIT lock is released) instead of printing; `wait=True` (`ensure_zone_folder`'s wait and `move_zones_onto`) retries every 2 s with no deadline while ccwuji refuses the widen because its folders lock is held (`ccwuji_folder_retry`). Called by
  `ensure_zone_folder`, by `move_zones_onto` for each zone whose move reports `moved` (at the new base), and by
  `cmd_squash` after a squash or rework returns (`held=True`).
- **`ccwuji_folder_retry(attempt, what) -> object`** (`bin/land_v55/ccwuji_folder_retry.py`) returns `attempt()`'s value,
  calling it again every 2 s, with no deadline, while it raises a `JjError` whose ccwuji answer is outcome `busy` naming `folders.lock`
  (exit 4 also means "ref moved", which is not retried). The first busy refusal prints `<what>: waiting for ccwuji's folders lock: <lines>`
  to stderr; any other exception propagates at once.

### bin/codeteam-land keep-sync: fast-forward a branch_keep branch to origin (v5.5)

- **`codeteam-land <m> keep-sync <branch>`** (`bin/land_v55/cmd_keep_sync.py`, `cmd_keep_sync`) fast-forwards a
  local `branch_keep` branch to origin's copy. On a team whose base is not main (temperare: base develop), main is a
  `branch_keep` branch, the Backporter's release line, moved on origin; this is how the local copy follows it. It
  writes no guard (Wuji's guard holds the refs).
- Refusals, in this order, each exit 5 with the branch unchanged: the team is not `[land] v55` (`keep-sync needs [land]
  v55`); a name `git check-ref-format --branch` rejects; the base (manifest `base`, default main); a name not in the
  manifest's top-level `branch_keep`; a ref the guard holds (`guarded_refs`: landing, integration, base); the branch
  checked out in any worktree of the repo (a ref move would leave that worktree's files behind; the message names the
  path); a branch whose local ref is a symbolic ref (checked under the lock before the fetch; the message names the
  target, since an update-ref through it would move the target); no local branch; origin's copy not a descendant of the
  local one (not a fast-forward; the branch is unchanged).
- Under the team's lock (`Lock`), it fetches `+refs/heads/<branch>:refs/remotes/origin/<branch>` from `origin`; a
  failed fetch exits 1. When the two are already equal it prints `<branch> already at <12 hex>` and exits 0 with
  the branch unchanged.
- Otherwise it first runs `cmd_install_hook`, as `install-hook`: it writes the union logs, unsets codeteam's config hook, checks none is left, writes no guard
  and prints `history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs`; a `hook.codeteam-land.` key still set
  stops it with `SystemExit` naming it (exit 1, under the lock, branch unchanged). Then `git update-ref`, under `CODETEAM_LAND_TOOL=1`, moves `refs/heads/<branch>` from the old hash
  to origin's with the old value checked, and it prints `<branch> <old 12> -> <new 12>`.
- It moves no guarded position (integration, base), so `v55-positions.json` is untouched.
- Tests: `tests/unit/land-v55-cmd_keep_sync.py` (unit) and `zone/tests/integration/land-v55-keep-sync.py` (a scratch
  team with a scratch origin: a fast-forward moves; a non-fast-forward, the base and an unlisted branch are refused;
  a symbolic local `branch_keep` ref is refused, with the base, the ref and `v55-positions.json` unchanged).

### bin/codeteam-land wo-pull: merge integration or landing into a work order tree

- **`codeteam-land MANIFEST wo-pull WO [--landing]`** (`bin/land_v55/core/wo_trees/cmd_wo_pull.py`, `wo_pull.py`)
  merges integration into the work order tree, or with `--landing` the team's landing branch (`[land].landing`,
  default `landing`; in a lab integration again, which is the base unless `[land].integration` names another).
  Exit 0 clean. Exit 2 when the merge fails: `<wo>: merging <branch> conflicts in:` and the conflicted files, the
  tree left mid-merge, or, when git refused to start the merge, git's own words and no conflicted file; either way
  followed by `Resolve it in the work order tree and commit, then queue it again.` Exit 5, nothing merged: an
  unknown work order, a v5.5 request folder (`wo-pull merges into git work order trees only`), or a tree with
  uncommitted changes to tracked files.
- The Stage 4 conflict notice (`bin/land_v55/core/review/landing_conflict.py`, `_conflict_text`) on a non-lab team
  names `wo-pull <wo> --landing`: to merge landing now when the work it conflicts with is landed, or, when that work is
  an earlier entry of the same queue-run batch still in its integration run (`share/codeteam_queue_batch.py`,
  `share/codeteam_batch_causes.py`), to wait until it lands or bounces, and merge landing only if it lands; in a lab
  it still names `wo-pull <wo>`. When the work it conflicts with is X, a member of the work order's own set merged
  before it in this landing and not landed, it says to merge X's branch into this work order's tree and run land again
  with the set. When no conflicting work order is recorded, it says no landed work order that changed these files is
  recorded and asks for a merge of landing now.

### bin/codeteam-land: landing teams and hourly queue-run

- Loading a landing team (`Team(<manifest>, create=...)`) refuses a manifest whose `[land]` has `enabled = true`
  and `v55 = false`. It prints shared's `dan.manifest.v54_refusal` line, and only that line, to stderr and exits 5
  (REFUSED), before any land folder is made. Every codeteam-land command therefore refuses such a team. When a
  promote restarts runners and loops (`request_runner_restarts`, `restart_repo_loops`), a refused sibling team is
  skipped without a NOTE, and the other teams restart as usual.
- `land` and `land-one` refuse on every team (exit 5) and point at `codeteam-land <manifest> squash <zone>`; v5.4
  landing no longer exists.
- Hourly, queue-run runs clean_idle, then finish_ended_folders, then remove_finished_v54_trees, then
  sweep_cache_shells, each on its own, so one failing (a stderr line `<name>: <Type>: <msg>`) stops neither the
  others nor the landings. A SIGTERM or SIGHUP during the hourly steps skips the steps not yet run, and queue-run
  exits 128+signal after the proof worktree is removed.
    - clean_idle also runs `make zone-clean` in each zone folder `zwt/<zone>` idle past `[land] idle_hours` (6) that
      holds build output. It runs `make zone-clean` with the no-wait flag (`CODETEAM_CLEAN_NO_WAIT=1` through
      `env_name`, below), which takes the zone's ZIT lock itself
      without waiting; clean_idle holds no lock of its own. So it never cleans while ZITs run, and a held lock skips
      the folder until the next pass.
    - sweep_cache_shells deletes each real directory `wo/<zone>/<name>` that no open work order record's tree names and
      that holds only generated entries (as in folder-remove's gone-workspace route above) or nothing. One an open
      record names is left silently; one holding anything else is kept, printing `kept <path>: no open work order names
      it, and it holds <up to 10 entries>`.
    - finish_ended_folders takes each live v5.5 request folder that is not joined and not
      held, idle past `idle_hours` (git's exact reading). It leaves a folder it cannot read (git
      cannot read it, or git lists more than 5000 changed paths), printing nothing. "Uncommitted changes" in
      finish_ended_folders, and in remove_finished_v54_trees' own check, never counts an untracked root `.test-record*`
      file (the zone tool's test records). A folder with a commit of its own
      past its zone and its record's `merge_parents` and no uncommitted changes is joined; while the zone's ZIT lock is held it is skipped silently
      until the next pass. A join that exits non-zero prints `kept WO: join exit N`, except exit 8, which prints
      nothing because its folder is already gone (ADR 0273); exit 3 (rebased onto a moved zone) also
      marks the record "finish_moved", and every later pass then prints `kept WO: rebased onto its zone; its tests run
      again before it joins` and never joins or removes it. A folder with commits of its own and uncommitted changes
      is kept with `kept WO: commits and uncommitted changes`. A folder with no commit of its own and uncommitted
      changes is kept with `kept WO: uncommitted changes in TREE`; its record stays live. A folder with no commit of
      its own and no uncommitted changes is removed, its record retired as "abandoned", printing `removed request
      folder WO (WORKSPACE)`. A removal the library or the file system refuses prints `kept WO: <error>`; one that dies (its
      reason on stderr, as when the folder is still there) prints `kept WO: exit N`; the pass goes on. A tool-check the sweep runs that exits non-zero, with any code, is
      recorded as a known failure (`known_failure`), so an unchanged folder is not checked again (ADR 0280). It sends no
      message.
    - remove_finished_v54_trees removes the tree of a v5.4 record (no "workspace") that is landed or retired: `git
      worktree remove --force --force`, or deletes the folder when git leaves it, then `git worktree prune`, and the
      record gets "tree_removed". A tree that is a symlink, or not under `<root>/wo`, is left, printing nothing. A
      tree git cannot read as its own work tree, or whose `git status` fails, is kept with `kept WO: cannot check for
      changes in TREE`; one with uncommitted changes other than untracked root test records is kept with `kept WO:
      uncommitted changes in TREE`; kept trees get no "tree_removed". A live record that is not queued, idle past
      `idle_hours`, has a commit at or after its cut, and has none of its commits off landing is retired as `wo-retire
      WO --reason carried` (without --force). wo-retire's dirty check
      (`git status --porcelain --untracked-files=normal`) counts an untracked root test record unless git ignores it,
      so such a tree, like any dirty tree, is kept with `kept WO: wo-retire exit N`; a file-system error with
      `kept WO: <error>`.
- **`land-hold`, `queue` and `land/landed.log`:** `land-hold <wo> --because '<reason>'` holds a queue entry, recording
  `"hold": {by, at, because}` (`by` is `CODETEAM_SESSION`, `?` when unset), and, for a queued
  work order, a bare `land-hold <wo>` is refused (exit 2) naming both forms (`say why, or release: land-hold <wo>
  --because '<reason>' | land-hold <wo> --release`); one with no queue entry gets `<wo> is not queued` (exit 5). The two
  flags cannot be given together. Under [land] v55 a name with no queue entry is taken as a squash's change.
  `land-hold <change> --because WHY` holds it out of every batch, recording `{zone, by, at, because}` in
  `land/v55-holds.json` under its change ID: exit 5 (`land-hold <change>: no zone's squash out is at <commit>`) when it
  is no zone's squash out; `<change> is not queued`, exit 5, for a name that names no change;
  `land-hold <change>: <error>`, exit 1, for any other library fault (`JjError`). `land-hold <change> --release` lifts it (exit 2,
  `<change> is not held`; a name that names no change releases the hold recorded under that name itself, and with none
  there is `<change> is not queued`, exit 5). `queue` then prints, after the entries, one line per held squash still
  out (its zone's squash out is still that change), `<change_id>  <zone>  HELD  waits: held by <who> <MM-DD HH:MM>:
  <reason>`; `--waiting-on` lists none. `queue` ends each line with `waits: <state>`, the first that applies:
  `held by <who> <MM-DD HH:MM>: <reason>`; `held, no reason recorded` (a hold of `true`, with no record); `the batch
  now running` (this team's Stage 2 batch; one another team runs under the same work-order name does not count); `<reviewer>'s review, asked <MM-DD HH:MM> (<age>)` for the reviewers still pending (several joined
  with `and`), or `review, no request recorded`; `its turn (reviewed, N ahead)`; `review <value>`.
  `queue --waiting-on NAME` prints only the entries waiting on NAME's review (any case), oldest request first, or
  `nothing waits on NAME`. A queue entry removed without landing appends a `land/landed.log` row
  `{time, wos, result, reason}`, with `result` one of `cancelled` (`reason` is `land-cancel --reason` else `no reason
  given`; plus `by`), `conflict`, `review findings` (plus `findings`, their ids), `set aside` (moved to `queue-stale`),
  or `integration failed` (a batch entry sent back to its zone; `reason` has the commit, the failing steps and, when
  its diff holds any, the frames)
  (`bin/land_v55/core/queue/cmd_land_hold.py`, `bin/land_v55/hold_squash.py`, `release_squash.py`,
  `held_squash_rows.py`, `hold_stamp.py`, `unknown_revision.py`, `squash_holds.py`, `entry_waits.py`, `waiting_rows.py`, `cmd_land_cancel.py`,
  `set_aside_entry.py`; `bin/land_v55/core/review/landing_conflict.py` (`conflict`),
  `bin/land_v55/core/review/send_review_back.py` (`review findings`); `share/codeteam_batch_send_back.py`).
- **`land <wo>` on a queued work order** still exits 5 with `<wo> is already queued`. For each member of its entry
  whose branch moved, it adds `; <member>'s branch moved past the queued tip (<tip 10> -> <head 10>): land-cancel
  <wo>, then land <wo>`.
- **`finding <feature> --wo <wo> ...`** refused with `feature <feature> has no work orders under review (...)` adds
  `; <wo> is under review in feature <G>` for each `--wo` whose Stage 3 review is pending under another feature
  (`share/lane_review_features.py`).
- **`reviewed <wo>` and `finding <feature> --wo <wo>`** (v5.4) name the state when they refuse (exit 5), from
  `bin/land_v55/core/review/review_refusal.py`: `<wo> landed at <time>: file the finding against the landed work with
  finding <feature> --wo <wo>` (`<time>` is `an unrecorded time` when the record has none); `<wo> was sent back at
  <time> and has not been queued again: nothing to record` (the row's `sent_back`, else its file's modification time);
  `<wo> is a member of the set <wo> + <partners>, which holds its verdict already` (a set member whose review is not
  pending). `finding` gives these lines, joined by `; `, for a `--wo` outside the feature's review, before the `has no
  work orders under review` refusal; a backlog or `--kind security` finding is not checked. `reviewed` on a pass by the
  reviewer already recorded at the row's tip, not sent back and not landed, writes nothing and exits 0 with `<wo>: pass
  by <R> already recorded at <tip 10>; nothing to record`. `finding` takes a set partner from the review rows' `with`,
  not the queue, while the filer owes a pending verdict on one member; a lone work order (no `with`) of the feature that
  the filer passed at its tip counts too; its finding is routed at once unless its review is still pending. `--kind
  security` takes any `--wo` with a review row of the feature or a landed record of the feature, whatever its review
  state. A work order in none of these states keeps its refusal: `reviewed` says `<wo> is not waiting for a Stage 3
  review by <R>`; `finding` says `<wo>: not landed work orders of feature <feature> (...)`, or `feature <feature> has no
  work orders under review (...)` when no work order of the feature is landed, under review, or a lone one the filer
  passed at its tip and that has not landed.
- Tests: `zone/tests/integration/land-moved-tip.py`, `tests/unit/test_lane_branch_head.py` and
  `zone/tests/integration/test_lane_hold_moved.py`; the other helpers named above are tested by their
  `tests/unit/test_lane_*.py` file.

### bin/zone-tool ledger: the ledger files are git-excluded

The ledger lives in `CODETEAM_LEDGER_ROOT` when it is set, whatever the current folder: a lane session's launch
script sets it to the folder codeteam's patrol, sweep and push-up read (`lane_ledger_dir`: the lane folder for a lane
without a `ref` on a team that lands with codeteam-land, else the lane's standing worktree), and `zone-tool backlog`
then names the zone after that folder. Unset, it lives at git top inside a checkout, else in the current folder.
Outside a checkout, nothing is excluded and there is no exclude warning.

In a checkout, every `zone-tool ledger` write (add, stage, close, first) adds missing `/.ledger.md` and
`/.ledger-closed` lines to the shared `info/exclude` (`git rev-parse --git-path info/exclude`), which every
worktree reads. It never rewrites other lines. An update failure warns but does not fail the ledger write. The
entries keep untracked ledger files out of `git add -A`, so push-up does not refuse them. A file already tracked
stays tracked. `zone-tool`'s test-record hash skips both files while they are untracked; a tracked one's changes count. It also skips untracked `.test-record*` files, and for a `.test-record*` file HEAD holds it uses HEAD's content (one HEAD does not hold is left out), so writing a record never changes the hash.

### bin/zone-tool test: test records

`zone-tool test` writes `.test-record.json`, or `.test-record-<key hash>.json` for a keyed run (not on a ccjin team:
see `bin/zone-tool on a ccjin team`).
`ZONE_KEY_DIRS` (a keyed run's key folders): colon-separated entries, each relative to the worktree top, absolute, or led by `~` (under HOME); the hash keys on the entry as written.
These fields belong to the test record, not the queue job:

| field | meaning |
|---|---|
| `commit` str or null | Full git HEAD commit SHA at the start of the run (the commit landing's Stage 2 reads); null when there is no HEAD |
| `clean` bool | At the start of the run, HEAD exists, no tracked path has staged or unstaged changes against HEAD (a tracked path whose name starts `.test-record`, at any depth, does not count), and there are no untracked non-ignored files except bookkeeping names `.test-record.json`, `.ledger.md`, `.ledger-closed`, `.comment-review`, names starting `.test-record`, and paths under `.codegraph/`. In a sparse request folder, the check covers only the git paths its sparse paths cover, read by the Git port’s `sparse_paths` with `git sparse-checkout list`: paths no sparse path covers and untracked paths under `cargo-target/` at the root do not count; when the sparse paths cannot be read (a refused `[land] history` or a git failure), the plain git check stands. `ZONE_HASH_IGNORE` does not exempt tracked changes or untracked files from this check |
| `group` str | `test_group()`: `CODETEAM_TEST_GROUP`, else `GROUP`, stripped; unset or empty in both means `unit` |
| `result` str | `PASS` (exit 0), `NO TESTS` (exit 0 and the whole output says no test ran, each line judged with its terminal colour codes stripped; a no-tests signal is test-one's `no tests`, pytest's `no tests ran`, vitest's `No test files found`, cargo's `0 passed; 0 failed`, a pytest stats line counting skipped tests or a vitest `Test Files` or `Tests` summary counting only skipped and todo; a line showing a test ran is a count above 0 of passed, failed, xfailed or xpassed, `Executed N tests` or Swift Testing's `Test run with N tests`, each with N of 1 or more, or a test-one summary, never a vitest `Test Files` summary. A run with a signal and no such line is NO TESTS, through test-one or not, unless it is the cargo filtered-out FAIL below, while some passed and some skipped is a run; errors are not a ran word; also, exit 0 without running the command, a run whose `--scope DIR` holds only placeholder files (`placeholder_only`, below)), `FAIL` (nonzero exit without a fault phrase (`BROKEN` below), recorded with that exit; or a nonzero run whose test-one output holds ran-no-test legs (`FAIL <files> (exit <n>, ran no test, <s> s)`) and no other failed leg, recorded with exit 1, reason `ran no test: <files>`, and `zone-test: FAIL: ran no test: <files>` printed; or a fresh exit-0 run, recorded with exit 1 and `zone-test: FAIL: <reason>` printed, of group `integration` or `validation` whose `--scope DIR`'s nearest root (`read_scope_root`: the nearest folder at or above DIR, below the worktree root, holding a `Package.swift`, `Cargo.toml` or `pyproject.toml`; the worktree's own `Package.swift` when no such folder lies between; zonetool 6838aa663, ADR 0224) has a `Package.swift`, never a parent's when that nearest root holds only a `Cargo.toml` or `pyproject.toml`, declaring a `.testTarget` with `path:` under `Tests/Integration/` (`Tests/Validation/`) and whose whole log, colour codes stripped, shows no test ran by the rule of a line showing a test ran above; or a fresh exit-0 run that `group_ran_none` does not already fail, recorded with exit 1, reason `cargo ran no test: <N> filtered out` (see `reason` below) and `zone-test: FAIL: <reason>` printed, whose whole log, colour codes stripped, shows no test ran and which is, in a unit run, one whose cargo `test result:` lines that read `0 passed; 0 failed` filter out N tests in all, N of 1 or more; in an integration or validation run whose log holds a cargo `test result:` line, a FAIL whatever N when the run's folder (the `--scope DIR`'s package, else the worktree root) holds a `.rs` file that is a test file by path (`is_test_file` with the team's `[land] test_globs`) under a folder of that group; unless `CODETEAM_RIT_SELECTOR` is set to a non-blank value (a RIT step's selector filtered it on purpose: then `NO TESTS` as above)), `HUNG` (the hang rule stopped the tree, exit 124), or `BROKEN` (nonzero exit and output containing, case-insensitively, a fault phrase: out of space (`no space left on device`, `database or disk is full` or `out of space`), package resolution (`could not resolve package dependencies`) or build database in use (`two concurrent builds running in the same filesystem location`), unless HUNG). Only `PASS` and `FAIL` can answer `--cached` or `--single`, and a `FAIL` of a `one <DIR>` key answers neither a filtered run, nor a `DIR` that is not a folder, nor a whole run that the whole-run guard lets through (a FAIL whose failure lines (test-one's `FAIL`, pytest's `FAILED` and `ERROR`, read from the run's whole log and its last lines) and `failing_files` name no existing path under DIR; with no failure line, its last lines and `failing_files`; a later pass in the same groups of any filtered run of DIR (`PYTEST_ARGS=-x` among them) or of a narrower DIR the failure named, a later whole pass of a wider DIR, or every test file the failure named deleted), since that rerun must run; `test-status` treats every current result but `PASS` and `NO TESTS`, including records with `TIMEOUT`, as a failure |
| `failing_files` list of str | `FAIL`: each test file vitest's failure lines name anywhere in the whole log (colour codes stripped, a project label skipped), once, in order of first appearance; `[]` for every other result or a log with no such line |
| `file_seconds` object | Each test file's seconds: repo-relative path to seconds (2 places), largest first. A pytest file's is the sum of its tests' setup, call and teardown durations across every leg of the run, read from the durations lines of the `--durations=0 --durations-min=0` every test-one pytest command carries (`DURATIONS` in `lib/dan/zone/cmd_test_one.py`; the command's layout is under zone.mk's kinds-by-name lines, below), its path resolved against the leg's rootdir (the last `--rootdir` word); durations lines printed before any `test-one: run ` line count too, their paths resolved against the run root; a script or `.sh` leg's is the wall seconds on its `ok` or `FAIL` line; `{}` when the log holds no durations lines and no script leg ended. The durations lines and pytest's `slowest durations` header go to the record's `.log` only, not to the run's printed output or the record's `tail`, so the tail keeps a failure's excerpt |
| `test_seconds` object | Each pytest test's seconds: node id (its file part resolved against the leg's rootdir, as `file_seconds`, then repo-relative, followed by `::` and the rest of the id) to the sum of its setup, call and teardown durations across every leg (2 places), largest first. Read from the same durations lines as `file_seconds`, including lines before any leg line; script and `.sh` legs add nothing; `{}` when there are none. One entry per test, no cap |
| `load_at_start`, `load_at_end`, `load_mean` numbers | The machine's 1-minute load average (`os.getloadavg()[0]`) at the run's start, at its end (read when the record is written), and the plain mean of the start sample, one sample at each hang-watch poll and the end sample; each to 1 place |
| `reason` str or null | `HUNG`: a `hung:` reason naming silent seconds, CPU seconds and the threshold; `BROKEN`: `<fault label>: <first matching output line>` (label `out of space`, `package resolution` or `build database in use`), stripped, cut to at most 200 characters around the matched phrase; for that FAIL, the sentence naming the `Package.swift` and the group's folder; for a ran-no-test FAIL, `ran no test: <files>` (the no-run legs' files, space-joined); for a cargo filtered-out FAIL, `cargo ran no test: <N> filtered out` (N summed over the run's zero cargo test-result lines), with `; <folder> has <group> tests (<file>)` appended in an integration or validation run (`<folder>` relative to the worktree root, `.` for it; `<file>` the first matching file in path order); null for other results. This is distinct from the queue job's `reason` |

`dan.zone.commit_state` reads tracked status and untracked paths through the Git port. For a sparse checkout,
`dan.paths.sparse.git_noise` filters each list using literal sparse entries. Only untracked files under the
root `cargo-target/` receive the build-output exemption.

`--scope DIR` names the folder the run tests: the record stands until something DIR's tests can touch changes.
What they can touch is read from DIR's nearest root (`read_scope_root`, as in the `result` row), so a
`pyproject.toml` child of a Swift package is its own scope, with its own record freshness, and never takes its
parent's (zonetool 6838aa663, creator #47966; ADR 0224). The cargo and Swift routes still find their package with
`package_of`.
**Under landing** (`CODETEAM_LANDING=1`; Orc-Dan #46194, ADR 0203), a record answers only a run on its own whole tree.
There is no scope answer, no widened-scope answer and no restamp. So land's rerun on the base never takes the record
of the batch tree, whose files under DIR may match. Outside landing, the scope rule above stands. When
`placeholder_only` (`lib/dan/zone/placeholder_only.py`) accepts DIR, the run does not start the command: it prints
`test-one: <DIR>: no tests` to stdout and the log, and records `NO TESTS`, exit 0, with every field a run records and
the given command. It accepts DIR when DIR is a folder inside the worktree and not the root, no package
(`Package.swift` or `Cargo.toml` below the root, `package_of`, or the root's own `Package.swift`, which the group gate
counts; a root `Cargo.toml` workspace does not count) lies at or above it, every file under it on disk (ignored and
untracked files included) is a placeholder (`.gitkeep`, `.keep`, `.DS_Store`), and no manifest (`Cargo.toml`,
`Package.swift`, `pyproject.toml`, `setup.py`, `package.json`) lies at any depth; a folder with no files counts. A
placeholder folder inside a package runs as usual, under that package's group gate.

**A Rust crate outside the unit group** (zonetool 7fd47b28c; Kong via Coord-zonetool #39887; ADR 0170). Outside
landing, zone-tool plans a crate's `tests/<stem>.rs` only in the unit group; outside it, a crate folder that plans no
cargo run is refused, exit 5, never recorded as `NO TESTS`. An externally symlinked crate resolving outside the
worktree is refused, exit 5, including when the requested path is an `.rs` file in that crate.

At landing (`CODETEAM_LANDING=1`), outside the unit group, `test-one` on a crate folder adds a cargo leg for each
`tests/*.rs`, `tests/<dir>/main.rs` and in-crate `[[test]]` path with a declared name, including in a root crate,
alongside planned Python or shell legs. A declared test name takes precedence over the file stem. Cargo legs also run
after a Swift plan, and alongside a `PYTEST_ARGS` file-narrowed plan. `CODETEAM_RIT_SELECTOR`, when set, filters test
names on non-unit cargo legs: one word is Cargo's test-name argument; multiple words go after `--` as libtest filters.
It is not passed to unit-group cargo legs. A folder with a `Cargo.toml` but no package of its own is refused as a
workspace, naming its member crates; a crate outside the worktree or with no integration target is also refused.
If cargo legs run no tests, the result is refused, exit 5, even if another kind ran successfully; an actual failure
takes precedence. When Swift and cargo both run, their combined exit takes the worst of failure (1), refusal (5), and
no tests (6), in that order. These refusals are never recorded as `NO TESTS`. In-crate `zit_*` tests
(`src/**/*_tests.rs`) have no zone-tool route yet.

**A Cargo test module file** (zonetool yynvomnqnquoyppkzlystvwvnulurxlk). Zone-tool's own test-one can plan
an `.rs` module under a crate's `tests/<target>/` as `cargo test --test <target-name> <module-path>::`, rather than
running the entire target. The module path joins its path segments below the target folder with `::`; a nested
`<dir>/mod.rs` uses the path of `<dir>`. Path segments must be identifiers, and the target root and each enclosing
module must declare the next module. For deeper modules, the declaring source is the enclosing `mod.rs` when present,
otherwise its sibling `.rs`. An enclosing module may be declared inline or with `mod name;`, but the leaf must use
`mod name;`. The reader counts top-level declarations, ignoring comments, nested block comments and string and character
literals; a declaration with a `path` attribute, including one inside `cfg_attr`, does not declare the default file.
The owner is `tests/<target>/main.rs` when present, using its declared `[[test]]` name or else `<target>`; without it,
the first declared `[[test]]` root in that folder can own the module. `main.rs` runs its whole target; the folder's
own `mod.rs` is not a module file and plans no run. A selector's positive filter words gain the module prefix, so
they narrow the selection. An unowned file, undeclared chain or invalid module path plans no run and is refused,
exit 5; an undeclared chain names its root and the declaring file and tells the reader which `mod name;` to add.
Whole-rerun selection includes a nested module file only when the owner-and-chain check plans it. A `[[test]]` name
also takes precedence over a file stem for a standalone test file in the unit group.

**A changed Swift target in a request folder** (zonetool 9d5644fca; Kong via Coord-zonetool #39917; ADR 0170). In a
request folder, `test-one` on a declared `Tests/Integration` or `Tests/Validation` target folder that holds a changed
file runs as that one target (`lib/dan/zone/whole_set_swift_target.py`). It holds only in a request folder; landing's
coverage of Swift targets is the landing plan's (land lane). zone-tool knows a request folder from `ccwuji status`
(fix-forward: today it looks for a `wo` folder in the real path, which any path holding `wo` would match).

A request folder's run outside the unit group of a folder or the lane's whole set is refused before any record answers and before the command runs: REFUSED on stderr, exit 5, no lock, no record. This applies when the folder's real path holds a `wo` folder, `CODETEAM_LANDING` is not 1, the group is not unit, and the target (`--scope DIR`, else the lane's zone) names the folder's root or any existing folder, a `~` form included; a file target is allowed (`lib/dan/zone/whole_set_refused.py`).

`--timeout N` and `--timeout=N` are accepted and ignored, with no effect since v5.2. There is no absolute runtime
limit. The hang rule requires both no output line for at least the whole window and CPU used by the root and
its descendants below the CPU threshold over that trailing window. HUNG takes precedence over an out-of-space
signature. The tree receives TERM, then KILL if the root has not exited within 15 seconds. Stderr says
`zone-test: HUNG: <reason>; stopped the run and every process under it`.

The shared settings are `CODETEAM_HANG_WINDOW` (seconds, default `600`) and `CODETEAM_HANG_CPU_PCT` (percent of one CPU,
default `1`). A missing, non-numeric, non-finite or non-positive value uses that setting's default. Both settings
reach zone-tool under the runner through the submitted job's `env`.

While `--single` waits for another run's lock, it prints
`zone-test: a run is already going in this worktree; waiting for its result` at once, with repeats scheduled every
`CODETEAM_HANG_WINDOW / 4` seconds using the job's environment settings. Waiting for the lock is not testing;
these lines provide output for the runner's hang backstop while the caller waits.

CPU samples include each live process's own and reaped-children CPU, so workers that start and exit between samples
still count. A failed process listing, missing root or failed per-pid CPU read makes the sample unknown; an unknown
sample in the trailing window prevents a hang decision, so a tree whose descendants keep exiting may be judged only
once a whole window of known samples passes. No sample in the trailing window also prevents a hang decision: no evidence is not evidence of idleness. Output lines and CPU at or above the threshold prevent a hang decision;
quieter or lower-CPU work can be judged hung. A descendant reparented out of the tree by a double fork to launchd
takes its CPU with it, so that work is not observed.

### bin/zone-tool clean: build output in a zone folder

Usage: `zone-tool clean [--no-wait] <zone root>`. The root must be a nonempty resolved path other than `/`, the top
of a Git worktree, and the checkout from which zone-tool runs; otherwise clean refuses with exit 2 and removes nothing.
The walk is `clean_tree` in `lib/dan/zone/clean_tree.py`. It walks the shared build-output folder names at every depth,
without entering `.git` or symlinks. A named folder that is not build output is kept and walked into, printing
`zone-clean: kept <path> (holds tracked files)`. Each removal prints `zone-clean: removed <path> (<N> bytes)`, followed
by `zone-clean: freed <N> bytes`. It removes each build-output folder it finds. A folder it cannot remove gets `zone-clean: could not remove <path>: <error>` on
stderr and the walk carries on. `freed` counts only the folders it removed, and the command exits 1 when any removal
failed (0 when all succeeded, 2 on a refusal). On a ccjin team the 1 passes through unchanged; zone-clean is not a run
job, so no verdict reads it.

When the root's Wuji record names a zone, clean takes that zone's ZIT lock
(`<git common dir>/codeteam-zit-zone%2F<zone>.lock`, the file land's `zit_lock` takes) around its walk and removals. A
zone folder (`zwt/<zone>`) whose record names no zone is refused, since cleaning it would take no lock while that
zone's ZITs may run. It removes nothing, prints `zone-clean: REFUSED: ROOT is a zone folder whose Wuji record names
no zone, nothing removed` and exits 2 (zonetool's clean-lock-by-path, 12661862c; ADR 0274). A request, attempt or
record-less folder whose record names no zone cleans with no lock, as before. A hand run waits up to the lock wait
bound (1800 s); `--no-wait` (`make zone-clean <name>=1`, where `<name>` is
`dan.paths.env_name("CODETEAM_CLEAN_NO_WAIT")`) does not wait. The flag is a `CODETEAM_` name so that SPEC v5.5
§30 step 3's prefix rule covers it: it becomes `CCDAN_CLEAN_NO_WAIT` at the flip, with every other key. `zone.mk`
reads it through `zone_env`, `zone-tool env-names` lists it, and every caller writes it through `env_name`, never
spelled out (ADR 0274). The old `ZONE_CLEAN_NO_WAIT` is not read. With the lock still held, in the `--no-wait` form or
after the bounded wait, clean removes nothing, exits 2 and prints exactly one stdout line:
`zone-clean: held by pid <pid> (<command>)`, `zone-clean: held by pid <pid>` when the holder recorded no command, or
`zone-clean: held by an unrecorded holder` when no readable holder record exists. It writes no `REFUSED:` line. Exit 2
alone does not mean held: callers match the line. When the lock remains held after the bounded hand-run wait, clean also attempts a nonblocking `zone-tool` `lock-wait` tool-fault write; `--no-wait` writes no fault line. The fault it records the elapsed wait and the lock path, with the holder pid when known. If that write fails it prints `zone-clean: lock-wait fault line could not be written` on stderr. A failure to take the lock is a
`zone-clean: REFUSED: could not take the ZIT lock of zone <zone>: <error>; nothing removed` refusal on stderr.

`make clean` runs `zone-clean` (`zone-tool clean <root>`) only when the repo's makefiles define no `clean` rule for the
goals asked for. zone.mk asks make's own database (`make -pnq` in the zone root, with the requested goals as
MAKECMDGOALS), so a `clean` defined in an included makefile, under a goal condition, or under a root path with a space
keeps the repo's clean as written. If that query fails, zone.mk adds no `clean` and prints a warning; it never
overrides or extends a repo's own clean. `clean` never touches the Ting index. A repo's own `test-one` is kept for any
root path, spaces included.

### bin/zone-tool commit-record: clean unit proof for a commit

Usage: `zone-tool commit-record <commit> [--key K]`.

On a ccjin team no line is written and the commit's ccjin receipts answer (`bin/zone-tool on a ccjin team`). Elsewhere
every finished `test` run with a commit appends one JSON line to
`<git_dir(root)>/zone-test-commits.jsonl`, in this worktree's own git directory, not in the working tree or the
common git directory of linked worktrees. Each line has `commit`, `clean`, `group`, `key`, `result`, `exit`, `time`
and `record` (the record's file name). Results include PASS, NO TESTS, FAIL, HUNG and BROKEN. If the bounded lock reaches its deadline, zone-tool appends the line once without the lock, with `reason: "lock-wait"` and `detail: "unlocked"`, and reports the unlocked write on stderr. The shared lock reports the fault.

A matching cached or single-run record also appends a line with `answered: true` when the tree is clean now and the
record's group (missing means `unit`) equals the current group. This applies both to `test` and to `job submit`'s
record-hit path. The line names the current commit and answer time, but carries the answering record's result and
exit; the original run's commit, cleanliness and group fields in the record are not rewritten. The snapshot used
for the existing cache lookup is reused. Cached answers, scope hits, `test-status` and `covered` keep their existing
outputs and exits.

The lookup resolves `<commit>` with `git rev-parse --verify <commit>^{commit}` and keeps log lines at that full SHA
with `clean: true` and `group: "unit"`. With `--key K`, only that key counts; K is normalized as for `test --key`
(`" ".join(K.split())`). File order decides the newest eligible line per key, not timestamps.

- Exit 0 when every key's newest line is PASS or NO TESTS; print the newest of them.
- Exit 1 when any key's newest line is neither PASS nor NO TESTS; print the newest such line.
- Both use one line: `<result> <time> commit=<sha> key=<key or "zone suite"> record=<file>`.
- Exit 2 when no eligible line exists, or the commit does not resolve; print
  `none: no clean unit-group record at <sha or the given text>`.
- Bad usage exits 2 with `usage: zone-tool commit-record <commit> [--key K]` on stderr.

Without `--key`, any key counts, including a filtered run. For proof of the zone's unit run, land must pass that
run's key: zone-test-one's normalized `one <DIR> ...` key, or the zone suite's empty key (`--key ""`). A passing
filtered run alone is not proof of the whole zone's unit run.

### bin/zone-tool grant: one more whole run in a request worktree

Usage: `zone-tool grant <worktree> <DIR> [group=G] [test-group=G] [cmd=H] [env:NAME=V] --reason TEXT`, or the full-key form
`zone-tool grant <worktree> one <DIR> ... --reason TEXT` (its words start with `one`), stored as given; words starting
`review` (`zone-tool grant <worktree> review <unit> --reason TEXT`) are stored as given too.

The short form names one counted whole-run key: a key the worktree's guard file counts under `whole`. A key's short
form is its words after `one` without its `owns=` word (`cmd=` stays, so a bare-DIR grant does not match a non-default command's key). The words match as a set, in any order, and DIR matches with
or without a leading `./`. The one match gets one more whole run, stored under its full key, and a `log` row
`{time, key, reason, by}` (`by` is `CODETEAM_SESSION`). No match exits 2 with the guard file unchanged and prints
`counted whole-run keys:` and each counted key's short form. Several (keys differing only in `owns=` or in DIR's
spelling) exit 2 the same way and print `name one by its full key:` and each matching full key. A damaged guard file raises, naming
its path, before any matching. If the guard lock reaches its deadline, the guard file is not saved, no grant is recorded, and grant reports the deadline on stderr and exits 7.

The budget: in a worktree whose path contains `/wo/` or `/requests/`, each key gets `ZONE_WHOLE_BUDGET` (default 4)
whole runs plus its grants. Past it, `zone-tool job submit` exits 5 with
`zone-test: REFUSED: this request worktree has used its <budget> whole runs of <DIR>.`, ending with the line
`zone-tool grant <worktree> <short form> --reason <why>` (unquoted). On a ccjin team the count rises as
`bin/zone-tool on a ccjin team` says.

### Ting sync before Jin starts

Land, Buildq, `codeteam-slot` and zone-tool run `ccting sync` in the worktree before they start Jin (SPEC v5.5 §1,
"Ting is synced before Jin starts"; `dan.adapters.ting_sync`). `CODETEAM_CCTING` names another Ting binary; without
it, `ccting` on PATH is used.

- **Once per operation and worktree.** One operation syncs each real worktree path once, and that result, success or
  failure, holds for every Jin launch in the operation. A Buildq job keeps its operation when its proof is repeated.
- **No second sync in the slot.** A `ccjin prove` or `tests-for` launch from Land or zone-tool tells the
  `codeteam-slot` wrapper it starts that the folder is already synced (`CODETEAM_TING_SYNCED`). A `ccjin proven`
  launch still waits for the sync but carries no such handoff, and no launch passes on an inherited one.
- **A failed sync starts no Jin.** The sync fails when Ting cannot be started, exits other than 0, or prints
  `Ting is building the index for ` on stdout, even with exit 0. The result is no verdict.
  - A `codeteam-land` command prints `<command> refused: <cause>; run it again` and exits 3.
  - A queue advance stops, and a recheck stays pending, for a later run.
  - Validation records a `could not run` row with the cause and sends no tool-fault notice.
  - A remembered known failure is not marked as retried.
  - A Buildq job settles `broken` with `could not start: <cause>`.
  - `codeteam-slot` refuses `ccjin prove`, `run` and `tests-for` (not their help or version forms) with
    `ccjin <verb> not started: Ting sync did not complete; no verdict, retry the call` and exits 7.

### bin/zone-tool on a ccjin team (SPEC-tatertot-stage5 5.1)

A ccjin team is one whose manifest (`CODETEAM_MANIFEST`, a leading `~` read as HOME) sets `[land] jin = 2`. The key
alone decides (SPEC v5.5 §1, "The key"; ADR 0170): `jin = 0`, `jin = 1` or no key is not a ccjin team, and neither a
`jin.toml` listed in `[land] root_files` nor one on disk makes one. Land's `runs_ccjin` and the session side's `uses_jin`
read the same key; their old `root_files` fallback goes (Orc-Dan #38648, Coord-shared #38982).
On a `jin = 0` team the zone guard refuses `ccjin prove`, `run` and `tests-for` in a team tree, wrapped routes
included, and `codeteam-slot` refuses them before admission. Jin's diagnostic commands and isolated tests of Jin
itself in a repository outside the team's trees still run (SPEC v5.5 §1, "The off switch refuses a team Jin call";
creator #47000 and #47016; ADR 0211).

**No `ccjin run`** (Bob, 2026-12-20, J-RUN-VERB (a), creator #37942; zonetool c0143f09f; ADR 0170). Jin has no `run`
verb. On a ccjin team, `test-one`, `test` and `job submit` refuse a DIR or `--scope` narrower than the whole tree, exit
5 before anything is queued, naming `ccjin prove --level <level>`; a whole-tree run is one `ccjin prove`. The steps
below, which run `ccjin status` and `ccjin run` on a DIR, are the Jin 1 path and hold for no team now; they are removed
with it. With no manifest or no such
entry, zone-tool works as the sections above say; so it does when a manifest is named but cannot be read or parsed, and then it
prints one stderr line per process, `zone-tool: CODETEAM_MANIFEST <path> cannot be read or parsed: <error>`.

**`test` and `test-one`** (and so `make zone-test-one` and `make zone-test`, whose queued job runs `test`). In `test` a request folder's non-unit-group run of
a folder or the lane's whole set is refused first (`whole_set_refused`, exit 5, as `zone-tool test` above says). After that no record answers, the given command does not run, and no `.test-record*`
file and no `zone-test-commits.jsonl` line is written. zone-tool runs `ccjin` on DIR (`--scope DIR`, else the lane's
zone `CODETEAM_ZONE`, else `.`) at the run's level: group `unit` is ccjin level `unit` and `validation` is `validation`;
`integration` is level `zone` when DIR selects a zone check, else level `integration`, never both. The binary is `ZONE_CCJIN`, else `ccjin` on PATH. A binary that cannot start prints `ccjin could not start: <error>` on stderr and is read as ccjin's `broken` answer (exit 2): `test` and `test-one` then give rc 2, and `covered` and `commit-record` give their own failing exit after that line. The steps:
1. `ccjin status --level <level> <DIR>`. A problem in a check file, an error answer or a status with no checks list prints why and
   exits 2. No check selected at the level prints `test-one: <DIR>: no <level> checks` and exits 8.
2. Type check first: the level-`unit` `command` checks under DIR (on an owns lane, among the lane's unit ids; none when it lists no unit checks) run in one `ccjin run <ids>`. A type check exiting 1 stops the rest
   (exit 1); any other nonzero exit stops it with exit 2.
3. Failing tests first: a check whose last receipt failed and whose runner is `pytest` runs `ccjin run <id> --failed`.
   Still failing, its whole run is skipped (exit 1); passing, it runs whole. A failed `command` check runs whole again.
4. The rest run in one `ccjin run <ids>`.

On an owns lane (its manifest `[[lanes]]` entry has `jin_checks`; the lane is the entry whose owns, joined with ':',
equal `CODETEAM_OWNS`, else the one named `CODETEAM_SESSION`; an entry with `jin_checks` needs a `name` key, since the reader finds the lane by its owns, else by its name, and takes the lane's name from that key; a nameless entry, a `jin_checks` table and no `name`, prints one stderr line, `ccjin: lane with owns <owns> has jin_checks but no name`, and for its zone or the repo root refuses with exit 2 and no ccjin call: `test`, `test-one`, `covered`, `commit-record`, `test-status` with no args, and `job submit`'s proven reading, which leaves the job to `test`; any other DIR keeps the folder form; a session with no lane entry at all acts as for no lane, bar the orc zone below) whose DIR is the lane's zone (its `path`, default `.`,
which is also the default scope) or the repo root (`.`, `./`, the root's absolute path, or a `~` form of it, a leading `~` read as HOME), ccjin is given the ids `jin_checks` lists for the run's level (for group `integration`, its `jin_checks.zone` ids, else its `jin_checks.integration` ids), in full and in listed
order, in place of `--level <level> <DIR>` and `<DIR>`. Any other DIR is read by what it is:
- A DIR that is an existing file runs alone as one `ccjin run -- <command>`: a `test_*.py` or `*_test.py` file through pytest, another `.py` file by the interpreter (`ZONE_PYTHON`, else `/opt/homebrew/bin/python3`), a `.sh` file by bash; no status call and no type check, so no check whose covers reach the file runs whole. Exit 0 is 0, 1 is 1, any other 2; any other kind of file prints `test-one: <DIR>: a by-file run takes a .py or .sh file` and exits 2 with no ccjin call.
- A folder zone's DIR (the repo root, or the `path` of a manifest lane, on a lane without `jin_checks` or with no lane; a session whose lane has no manifest entry (orc with no `orchestrator_jin_checks` too) acts as for no lane, so its own zone is a folder zone only where some lane lists it as a `path`) is named by the ids of its own checks at the level: those declared in the `jin.toml` files at or under it, less those under a lane's path nested inside it (its own `jin.toml` first, then the others in sorted path order). For group `integration` they are its level-`zone` checks, else its level-`integration` checks. With none, it prints `test-one: <DIR>: no <level> checks` and exits 8, with no ccjin call.
- An existing folder that is no zone (on an owns lane, any folder but its zone and the repo root) runs as one command check (below).
- Only a missing DIR keeps the folder form, `--level <level> <DIR>`, and exits 8 when it selects no check at its level.

A lane that lists no ids for the level prints
`ccjin: lane <name> lists no <level> checks (jin_checks.<level>)`, exits 8 and makes no ccjin call; a nameless lane still exits 2.
The orchestrator session (CODETEAM_SESSION `orc`), when the manifest has a top-level `orchestrator_jin_checks` table, is
the zone orc (SPEC-tatertot-stage5 §1 "An owns zone's check lists"): path `.`, owns `orchestrator_owns`, matched only
after the owns and name matches, so a queued step carrying a lane's CODETEAM_OWNS still gets that lane. Its check lists
are that table's levels. A level with no ids prints `ccjin: the orc zone lists no <level> checks
(orchestrator_jin_checks.<level>)` and refuses as a lane does. Without the table, orc acts as a session with no lane
entry.
The manifest's `[[lanes]]` key `jin_checks` is a table of level to check ids; team.json carries it only when the
manifest has it. On a ccjin team, any lane's `jin_checks.unit` must be a non-empty list of id strings, and an owns lane
(`owns`, or `path = "."`) that is not pinned (no `ref`) must carry it; the render refuses a lane that breaks either
rule. An entry carrying `jin_checks` with no `name` makes `sync_lanes`, and through it the render and
`codeteam sync-lanes`, refuse before anything is written.

In a Wuji request folder (a `.git` file naming a git dir that holds a `wuji-folder.json` of kind "request"), a `ccjin run <ids>` from `test` or `test-one` first adds the files the named checks cover that the folder lacks: the covers come from `ccjin checks --json`, are expanded to files at `@` and never widened as a folder, and the work runs under a lock in that git dir, with the added paths in `codeteam-ccjin-widen.json` there. After the run, also on failure, interrupt or SIGTERM, it removes exactly those paths. Covers are matched in Python against file_list at @ (ccjin_cover_files), by jin's cover rule: `*` and `?` stop at `/`, a matched path takes in everything under it, and `[`, `]`, `{` and `}` are literal. A ccjin run's one-run widen calls codeteam_jj.widen_for_run (it records no need and returns only the paths gained, () when none) and narrows afterwards with codeteam_jj.narrow_folder(folder), which takes no paths and sets the checkout back to the request's own paths. A `ccjin run` that answers `not checked out` with `paths` (paths beyond the named checks' covers, such as a top-level file of a `covers = "package"` check, which `ccjin checks --json` lists with no covers when no receipt answers) has the listed paths and folders widened the same way, together: their files at `@`, or the listed paths themselves when those give no file, are added and recorded in the same file, and the run is repeated; an older ccjin build sends one `path`, read as `[path]`. This repeats while a refusal adds a path; the first refusal that adds none is the answer. A narrow that fails prints one line and keeps the file, and the next run narrows the leftovers first. An error answer to `ccjin checks --json`, or one with no `checks` list, is the run's answer: nothing is widened and no run starts. A `JjError` from expanding the covers or from a widen answers `{"verb": "run", "error": "broken", "reason": "request folder not widened for the run: <error>", "exit": 2, "next": ""}` with no further run; the narrow still runs. A `ccjin run -- <command>` (a file, a command check) adds nothing.

Each call prints `ccjin run <words>`, then one line per check. The exit is 0 only when every selected check is proven; 1 when any check failed, a mixed run included; 8 when the run selects no check at its level; 2 for every other end (no tests, a check neither proven nor failed, a ccjin error, a status with problems, an error in zone-tool itself). The runner settles 8 and 2 broken; land records 8 as skipped. `zone-tool test` with a non-blank `PYTEST_ARGS`, `SWIFT_TEST_ARGS` or `CARGO_TEST_ARGS`, or with a `--scope` that is an existing folder and no zone, runs the given command as one command check, `ccjin run -- env CODETEAM_CCJIN_INNER=1 PYTHONDONTWRITEBYTECODE=1 [NAME=value ...] <command>`, where each of `PYTEST_ARGS`, `SWIFT_TEST_ARGS` and `CARGO_TEST_ARGS` that is non-blank rides in the prefix as `NAME=value`, its value stripped, in that order, so a narrowed run's receipt is kept apart from the full run's; exit 0 is 0, 1 is 1, any other 2. `zone-tool test-one <DIR>` of an existing folder that is no zone runs the same way, with the command `<ZONE_PYTHON, else /opt/homebrew/bin/python3> <this tree's bin/zone-tool> test-one <DIR>`. A `test-one` with `CODETEAM_CCJIN_INNER=1` takes the planned run (the one the sections above describe, which honours `PYTEST_ARGS`) and does not start ccjin again.

**The budget.** `zone-tool job submit` still refuses past `ZONE_WHOLE_BUDGET` plus grants (exit 5, the same text). The
count of `whole[key]` rises only after a `zone-tool test` on a folder DIR, whatever its filter words, whose whole call (step 4) ran a check (`"answered": false`). The type-check call and the `--failed` calls
never count, so one test counts at most one whole run. A run answered wholly from receipts costs nothing. Submit answers
with no job and no guard when `ccjin proven` for the session's zone at the level answers proven (not on a managed worktree that has a comparison base, "The comparison base" below: the job is always queued); submit then prints the answer's receipts and `zone-test: PASS (exit 0, proven: no job)` and exits 0, with or without `--wait`. A read that cannot answer prints its error and is read as not proven. When the answer is not proven, the job is queued, and the runner runs it, or job submit's fallback does when no runner is live. On an owns lane the selection is the lane's zone at the level ("Reading the proof"; ADR 0251).
An answer selecting no check is not proven, nor is a nameless lane's zone or repo root, nor a folder zone with no own checks at the level, nor a scope that is an existing file or a folder that is no zone (neither asks ccjin), so the job goes on and `zone-tool test` exits 8 (2 for a nameless lane; for a file or a folder that is no zone, the exit of its one ccjin run). The type-check guard
(`ZONE_CHECK_CMD` / `make check`) and the whole-rerun lock do not apply: step 2's level-`unit` `command` checks and
step 3's `--failed` run take their place.

**The comparison base.** zone-tool's `ccjin prove` (a job's proof, its fallback and `commit-record`) passes `--base` in
a managed worktree of the team (`dan.zone.jin_proof_base`); elsewhere it passes none.
- A request folder (`wo/<zone>/<name>`): the work order record's `zone_boundary`, else its `base`, moved to the merge
  base with `zone/<zone>` once the zone has been merged in past it (`commit_own_base`). The base must be in HEAD's
  history.
- A zone folder (`zwt/<zone>`) or `jj-integration`: the merge base of HEAD and the team's base branch.
- When no base can be worked out (the manifest cannot be verified against the folder, the record is missing or names
  another folder or zone, or there is no common base), nothing falls back to HEAD: `job submit` prints
  `ccjin comparison base unavailable: <cause>` and exits 5, and a run reports no verdict.
- `ccjin proven` takes no base, so `job submit` does not use it to skip the job where there is one. A queued proof is
  shared only between jobs with the same base.
- `test-status` and `covered` do not read `ccjin proven` where there is a comparison base, or where none can be worked
  out: they print why (`ccjin proven cannot answer: it accepts no comparison base, and this worktree is compared with
  <base>`, or `ccjin comparison base unavailable: <cause>`) and exit 2. The `ccjin proven` reads described under
  "Reading the proof" hold only for a worktree with no comparison base.

**Reading the proof.**
- **A Jin 2.0 read is zone-wide** (zonetool #50652, Kong, via Orc-Dan #50687; ADR 0251). `ccjin proven` takes only
  `--level` and `--zone`, so a lane's `jin_checks` ids (the orc zone's `orchestrator_jin_checks`) narrow no read.
  `test-status`, `covered`, `commit-record` and `job submit`'s proven reading ask for the session's zone at the level,
  the lane's zone on an owns lane, and every check Jin holds for that zone counts. A lane entry with `jin_checks` and
  no `name` is still refused as these bullets say, exit 2 with no ccjin call, since it is a manifest error.
- `zone-tool test-status` reads `ccjin proven` for the session's zone (a session with no zone named reads with no `--zone`): exits 0 and 1 are kept, any other answer is 2; a ccjin that cannot start exits 2 with one line, `ccjin could not start: <error>`. On a nameless lane with no args it exits 2 with no ccjin call, the stderr line its one line.
- `zone-tool covered` reads `ccjin proven --level zut --zone <zone> --json` (zut is Jin 2's unit level; a session with no
  zone named reads with no `--zone`), which runs, builds and writes nothing (Jin 2.0
  has no `status` verb; zonetool #50579 via Orc-Dan #50589; ADR 0249). On an owns lane the zone is the lane's zone; a
  nameless lane with its zone or the repo root as DIR exits 2 after the stderr line, with no ccjin call. Exit 0 when the
  answer says the zone holds at the unit level for the code now; 1 when it says it does not, printing `not covered: no
  unit check is proven on this exact code`; 2 when ccjin cannot start (`ccjin could not start: <error>`) or its answer
  cannot be read. Push-up's record door reads it unchanged.
- `zone-tool commit-record <commit>` proves a clean checkout of the commit with `ccjin prove` at the worktree's level:
  any failed check exits 1, a clean proof exits 0. `prove()` prints Jin's proof through `print_proof`, the same path
  `run_proof` uses, and refuses a commit proof (exit 2) unless `is_clean_head` holds. `--key`
  cannot narrow under ccjin; it is ignored, with one printed line. On a nameless lane it exits 2 with no ccjin call,
  the stderr line its one line.

**Counting runs.** Each `ccjin run --json` that made or answered a check and did not exit 2 carries `saved.runs_made` and
`saved.runs_answered` (SPEC-tatertot-stage5 4, 5.1 "Done when"). ccjin also appends one line to `~/.local/state/ccjin/savings.jsonl` for each `ccjin run` call that
made a run or was answered from a receipt and did not exit 2; each line holds `time`, `folder`, `verb`,
`output_tokens` and `baseline_tokens`.

**zone-tool's run log.** Each `ccjin run` zone-tool makes on a ccjin team (`zone-tool test` and `test-one`, through `ccjin_test` or `ccjin_command_run`) appends one JSON line to `<CODETEAM_LEDGER_ROOT>/ledger/reports/ccjin-runs.jsonl`, beside the coordinator's other reports. Each line holds `time` (ISO 8601 UTC, seconds), `zone`, `words`, `exit`, and `runs_made` and `runs_answered` copied from the answer's `saved` object when ccjin gave them (absent stays absent). When `exit` is not 0 the row also holds the answer's `error`, `paths` (or `path`, from an older ccjin build) and `reason`, each where the answer has it, and, when ccjin wrote to its stderr, `stderr`: the last 20 of those lines, newlines stripped, in order. It is written only when `CODETEAM_LEDGER_ROOT` is set. Unset or blank, or when the write fails, zone-tool prints one stderr line and writes no row; the rc does not change. Each ccjin call zone-tool makes through this log (`status`, `checks`, `show` and `run`) passes ccjin's stderr on once ccjin has answered, not as it is written. `status`, `show`, `proven` and `covered` calls are not logged, and neither are codeteam-land's own `ccjin run` calls (G4/G7/G9, in the "ccjin teams at G4 and the landing" bullet under the land section).

### bin/zone-tool review_findings: review findings in a request folder's guard file (SPEC-tatertot-stage4 §4.2)

The guard file `<git_dir(folder)>/codeteam-test-guards.json` (`_guards_load_strict`/`_guards_save`) holds a
`reviews` list. Each row is `{unit, review, verdict, security, findings, time}`; `security` is true when the row
has findings and every one is kind `"security"`. Each finding has `where` (file:line), `reason`, `kind`
(`"security"`, another kind, or null), `text`, `severity` (the reviewer's digit, normally 1, 2 or 3, or null), `owner` (the `zone` the
caller passes) and `wo` (the work order). The hooks lane's review hook (share/claude-hooks/review-record.py, tested by
tests/runtime/integration/test_zone_guard_review_record.py; it lands with the hooks lane's change) is a PostToolUse hook
on Agent/Task calls whose `subagent_type` is `change-reviewer` or `spec-guard-check`. It passes the unit from the
brief's `Unit:` line; the review type `join` or `resume` from a `Review:` line, else `counted`; the verdict `PASS`
(change-reviewer PASS or PASS WITH FINDINGS, spec-guard-check CLEAR) or `FAIL` (FAIL, FINDINGS); every finding parsed
from the return on a FAIL, and only its `"security"`-kind findings otherwise; zone = `$CODETEAM_SESSION` (or `"?"`); and
wo = the worktree folder's name. When record_review raises, the hook tells the lead the review was not recorded and
never fails the tool call. record_review stores the unit, the review type (`review`), the verdict and the findings
(rebuilt with `owner` and `wo`); it checks none of them.

The writer is `record_review(folder, review, *, zone, wo, ports) -> dict` in `dan.zone.record_review`, for the hooks lane's review hook to call. `review` is
`{unit, review, verdict, findings}`, each finding `{where, reason, kind, text, severity}`. It collapses the unit's
whitespace, adds `owner` = zone and `wo` = wo to each finding, sets `security` and `time`, appends the row (re-read,
append, then atomic replace through a temp name unique to the write, all under the guard file's lock
`<git_dir>/codeteam-test-guards.json.lock`) and returns it. A guard file that cannot be read or parsed raises rather
than being replaced. If the guard lock reaches its deadline, the review is not written; `record_review` raises a timeout naming the unit and verdict and asks the caller to record it again. zone-tool's other guard-file writers (the test guards, `zone-tool check`, `zone-tool grant`)
take the `reviews` rows on disk when they save, under the same lock, so a review recorded meanwhile is kept; they
too raise on a guard file that cannot be read or parsed rather than replacing it. A `zone-tool job submit` that would
queue a run refuses a damaged or unreadable guard file with REFUSED (5), naming the file; the file is left unchanged and
no check runs. A submit answered from a record, joined to an identical queued job, run inside a running job, or landing
does not read the file.

The read is `review_findings(folder, *, ports) -> list[dict]` in `dan.zone.review_findings`. Land binds the ports in `dan.program.zone.land_zone`. The result includes every finding of every
recorded review, in record order, each `{"where", "severity", "owner", "text", "wo", "kind", "reason"}`. A folder
that is gone, or where git's English message says it is not a git repository (any other git failure, or a localized
git, raises), returns `[]`, as does one with no guard file or whose guard file has no `reviews`; a row with no
`findings` has none. A folder inside a worktree reads that worktree's guard file. Anything else that could hide a
finding raises rather than reading as none: git missing from PATH, a guard file that cannot be read or is not valid
UTF-8 or JSON, and a damaged one whose `reviews` is not a list, or holds a row that is not an object, a row whose
`findings` is not a list, or a finding that is not an object (ValueError naming the guard file). Land's removal hold is
to call it on a request folder or work order tree before any command removes it (through `security_findings`, from `remove_request_tree`, which removes a v5.5 request folder for the close, `folder-remove` and the cleanup of a folder whose lead ended without joining (a folder still there after the removal, or made again since, that is a real directory inside `wo/` holding only generated entries is deleted by it; any other leftover is kept and the call dies); `cmd_wo_retire`, which closes a v5.4 work order's tree; and `remove_finished_v54_trees`, which removes finished v5.4 trees; SPEC-tatertot-stage4 §4.2) and keep the findings with `kind == "security"`.

### The build queue: job files, the runner's state, and `zone-tool job` (settled S-16)

Every test run and every gated build (`swift`, `cargo`, `xcodebuild` through `bin/codeteam-slot`) is one job file in the
queue folder Q. One runner (`bin/codeteam-buildq`) decides which job starts; nothing else starts a queued job. `codeteam-buildq install` generates the runner's launchd plist from the machine's home (SPEC-launchd-labels 1.3).
Design: `zone/docs/build-queue.md`; decisions 134-160 in v2/DECISIONS.md, results in v2/RESULTS.md.

The program entry functions `buildq.entries.buildq.buildq`, `buildq.entries.slot.slot`, and
`buildq.entries.watchdog.watchdog` each take `(root, argv)` and return an exit code. The corresponding
`bin/codeteam-buildq`, `bin/codeteam-slot`, and `bin/codeteam-watchdog` programs call those entries.

**sccache wrapper.** `bin/sccache-wt/sccache` (the `RUSTC_WRAPPER`) ends by running the sccache binary (`CODETEAM_SCCACHE_BIN`, under Environment knobs below, which also names the fixed `TMPDIR` it sets); that applies only to a call that reaches sccache (a non-incremental compile), not to an incremental one, which runs rustc directly. Tests set the knob to stand in for sccache.

**Paths.** Q is `$CODETEAM_QUEUE_DIR` (land and zone-tool read a leading `~` as HOME; `codeteam-slot` and the runner read it raw until buildq expands it), else `<codeteam>/run/queue`, created 0700 because a queued or running run job holds the
submitter's whole environment. `Q/..` is `<codeteam>/run`. The config is `$CODETEAM_QUEUE_CONF`, else `Q/../queue.toml`; it is read at
every decision, and a missing or unreadable file means the defaults.

**What is in Q.** `Q/<ticket>.json` is a job; `Q/<ticket>.log` is a run job's output; every name starting with `.` is
private (`.lock`, `.runner.lock`, `.<ticket>.json.tmp`, `.fallback-claims`: the tickets of zone-tool's fallback
claims). A reader of Q (the deck, `zone-tool job status`, a waiter)
reads only `*.json` and skips names starting with `.` and `*.tmp`. The ticket is `YYYYmmdd-HHMMSS-` plus 6 hex digits.
Beside Q: `queue.toml` (config), `queue-runner.json` (the runner's state, below), `queue-history.jsonl` (one line per
finished run job: `hkey`, `class`, `cpu_seconds`, `wall_seconds`, `finished`; `hkey` is the job's `key`, or
`"suite " + " ".join(command)` when the key is empty), `buildq-holds.log` (the hold log). The runner appends one JSON line to it each time a queued job's `hold` or `behind` changes (and when a job is first seen held): `{event: "hold", time, ticket, hkey, worktree, hold, behind, value}`. `hold` is `swap`, `unpriced`, `warm`, `tree`, `lane`, `share`, `ceiling` or `budget`, the first that applies; `behind` is the ticket of the running job holding the worktree and port (`tree`) or of the class head when that is another job, else `null`; `value` is what the hold was judged on (for `tree`, the port) and does not count as a change. It keeps a line while its ticket still has a job file or while within `retention_hours`, whichever is longer; `buildq.log` is launchd output for the runner and holds no hold lines. Which job starts and when is unchanged.

**Writing.** A job file is written atomically (a temporary `.<ticket>.json.tmp`, then `os.replace`), mode 0600. Every
read-modify-write of a job file holds `flock(Q/.lock)` (LOCK_EX), briefly: never across a wait, a build or a scan of Q.
Readers take no lock. The runner holds `flock(Q/.runner.lock)` while it serves Q: a free lock means no runner serves it.
At an idle exit the runner releases it, rechecks Q once, and exits or retakes it (D506).

**Job file.** Times are epoch seconds except `stopped`, which uses monotonic seconds for signal escalation. A run job is `zone-tool test`; a slot job is a build that `codeteam-slot` runs
once the runner marks it running: it execs `bin/buildq/slot/run_tool.py`, which keeps the pid, runs the tool as its child (a gated xcodebuild under the silence watch), records the tool's exit in the job file and ends the way the tool did.

| field | meaning |
|---|---|
| `ticket` str | the job's id |
| `kind` | `"run"` or `"slot"` |
| `class` | `"land"`, `"full"`, `"post"`, `"pre"`, `"dev"` |
| `key` str | the record key (run); `"slot <tool>"` (slot) |
| `command` [str] | argv: after `--` for a run job; `[tool, *args]` for a slot job |
| `worktree` str or null | the git top level of the submitter's folder |
| `jin_base` str, absent without one | the comparison base `job submit` recorded for a Jin proof; the Buildq runner passes it to `ccjin prove` as `--base` |
| `env` {str: str} | run: the submitter's environment while the job is queued or running, adopted and fallback jobs included, so a job can be re-run exactly (Bob, Q-18), except secret values: a variable whose name matches the secret-name list (one list, which creator can extend; today names holding `TOKEN`, `KEY`, `PASS`, `SECRET`, `AUTH`, `CRED`, `COOKIE` or `DSN`) is stored by name only, marked dropped, and a rerun takes its value from the runner's own environment at that moment, failing with the variable's name when the runner lacks it (buildq 7c931ca93, creator's security order #39968; Orc-Dan #40070; ADR 0170); `{}` once it settles (done or broken, a cancel included), and the runner empties every settled record already in Q when it starts (D560); slot: `{}`. The deck never shows it (S-16) |
| `team` str or null | the first `team-<x>` folder in `worktree`. The runner takes a job's team from this field when it is a non-empty string, else from that folder; a job with neither has no team |
| `session` str or null | `CODETEAM_SESSION`; empty is null |
| `submitted`, `started`, `finished` | `started` and `finished` are null until they happen; a run job's `started` is stamped again just after its process is spawned |
| `pid` int or null | run: the `zone-tool test` child (null from marking to spawn; zone-tool fallback: the submitter's pid from the claim, then the detached child's once it starts); slot: the waiting `codeteam-slot` process, which execs `bin/buildq/slot/run_tool.py` and keeps the pid; `run_tool.py` runs the tool as its child (a gated xcodebuild under its watch); zone-tool's `job wait` and `job submit --wait` read it: a running job whose pid is null (buildq's mark before the spawn) is live to them while a runner serves the queue, and one whose pid names no live process, or a zombie, is gone (see `job wait`) |
| `pid_stamp` float or null | zone-tool fallback only: a time taken after the process `pid` names had started, written in the same write as each `pid` (at the claim for the submitter, and after the spawn for the detached child), so a child that forks late is never read as a reused pid. `pid_started` reads it for a fallback job, which is then verified and judged gone like any other job (shared #48456; ADR 0206 amendment 5). Null on a fallback job written before the field |
| `state` | `"queued"`, `"running"`, `"done"`, `"broken"` |
| `record` str or null | run: the record path; null for a ccjin team's run job (ccjin's receipts are the record); slot: null |
| `cost` float or null | CPU units against the budget; see build-queue.md |
| `estimated_start` float or null | refreshed at each decision, for queued jobs |
| `position` int or null | 1-based place among the queued jobs of the same class, in the class's start order; null once not queued. The team guarantee and the quick lane may start a job ahead of its place |
| `hold` str or null | why a queued job is not starting, written at each decision: `"warm"` (its `warm_lock` is flock-held) or `"swap"` (the guard holds its class); null otherwise and once not queued |
| `warm_lock` str or null | `<git dir>/codeteam-warm.lock`; null when `CODETEAM_WARMING` is set. A held lock keeps the job queued |
| `test_flags` [str] | run: the `zone-tool test` options (`--key`, `--salt`, `--scope`, `--timeout`, `--cached`, `--single`); slot: `[]` |
| `tool` str | run: absolute path of the `zone-tool` that submitted; slot: the wrapped tool's name |
| `record_mtime` float or null | run: the record's mtime just before the start (null if none); a record counts as this run's only when it is newer |
| `exit` int or `"unknown"`; null only while queued or running | how the process ended: its exit code; minus N when signal N killed it; `"unknown"` when no exit was collected (the job never started, the runner adopted it after a restart, its `codeteam-slot` process was gone, or it was cancelled while queued). A slot job records its own exit when its tool ends |
| `exit_reason` str or null | written only at settle, not at submit: `"killed by SIG<NAME>"` when a signal killed the process (a runner, `codeteam-slot` or zone-tool fallback job; `"killed by signal N"` for a number with no name); the cause when `exit` is `"unknown"` (`"cancelled"` for a job `zone-tool job cancel` took out of the queue); null for a plain exit code. `reason` keeps its meaning |
| `result` str or null | the record's `result` (`PASS`, `NO TESTS`, `FAIL`, `HUNG`, `BROKEN`, and on a ccjin team `SKIPPED`: a proof that exited 0 with every test skipped, which never counts as a pass (buildq 53d0f3730; Orc-Dan #38187; ADR 0170); existing `TIMEOUT` records still read). `BROKEN` denotes an out-of-space phrase match as described above; it never answers `--cached` |
| `reason` str or null | why `broken`, `"fallback: ..."` when the submitter ran it itself, or `"hung: ..."` for a run job the backstop stopped |
| `fallback` bool | the submitter ran it itself because the queue was unavailable |
| `answered` bool | only on a `done` run job that `zone-tool test` answered from an existing record instead of running (`--cached` or `--single` found one): true. Its `result` and `exit` are that record's, and the history gets no line |
| `guarantee` str | only on a job the team guarantee or the quick lane started: `"team"` or `"quick"`, written with its `running` mark (a team with a startable job waiting and nothing running starts its first job ahead of the classes, over the budget if need be; then, while fewer than 4 quick jobs run, the oldest startable queued quick job (a cargo slot job, or a run job whose median wall time over at least 3 recorded runs is under 60 s) starts outside the budget; see build-queue.md). A job the classes started has no such key |
| `stopped` float | only after a hung run job's stop: monotonic seconds when SIGTERM was sent (SIGKILL follows on a later decision at least 10 s later). A cancel always writes the stop. For a run job the runner started, it sends SIGTERM only when the pid is proven the job's, alive and started no later than the job's start stamp (`dan.model.job_alive`), and the runner sends the SIGKILL. A job with no start stamp (a run job never stamped) gets the stop and no signal, and the cancel prints `stop written, no signal sent`, since a reused pid is the risk. A fallback job, stamped or not, gets the stop and no signal from the cancel. The fallback run is the job's pid and is the one that escalates: it reads the stop within a `CODETEAM_BUILDQ_TICK`, SIGTERMs its test's process tree and SIGKILLs it 10 s later, on every team (on a ccjin team, `ccjin prove`'s tree, `run_proof`). The job then settles broken with reason `cancelled`. Off a ccjin team the run is also recorded BROKEN in the test record. On a ccjin team no test record is written, as for every run there (`bin/zone-tool on a ccjin team`). A SIGTERM from the cancel would end the fallback run before that read, and a test that ignores SIGTERM would outlive it. So `stopped` is absent for a null, dead, reused or unstamped pid (zonetool 4a20c02ef; Coord-zonetool #39850; ADR 0170; ADR 0229) |

States. A submitter writes `queued`. The runner marks `running` (a run job gets its `pid` a moment later), then `done`
or `broken`. `queue.toml`'s `[job_env]` keys `drop_affixes` and `drop_parts` are read independently: a value that is not a list contributes no extra patterns and produces a stderr diagnostic without disabling the other key. Invalid list entries are dropped individually with a diagnostic; valid entries still apply.

A submitter or `codeteam-slot` that cannot get a runner marks its own job `running` with `fallback: true`
only while it is still `queued` (a compare-and-swap under `Q/.lock`), runs the work itself (zone-tool: in a detached child in its own session, which marks `done` itself even if the submitter is killed; the submitter settles a child killed before it settles with exit minus the signal number and its `killed by SIG<NAME>` reason; codeteam-slot: in its own process, through `run_tool.py`, which marks `done` with the tool's exit), and marks `done` at the end. The zone-tool child is spawned with the client's environment less `CODETEAM_BUILDQ_TICKET`, under `codeteam-slot --always`, so the slot takes a turn of its own rather than reading the fallback's claim as a held one. The child then sets `CODETEAM_BUILDQ_TICKET` to its job's ticket for its own process and the calls nested in it (`job submit`, above; ADR 0231 and its correction). The zone and share folders go on its `sys.path`, not `PYTHONPATH`, and `run_here` adds `bin` (for `buildq.exit_fields`) last.
`broken` means the job cannot finish: pid null while running and no child of the runner's (reason `the runner stopped before it started this job`); a queued job whose write gave up waiting for `Q/.lock` (reason naming `Q/.lock`); a queued job whose own work raised in 3 decisions running (the error in its reason); a running slot job in either case, once its process is gone; a running run job in either case whose process is over and which no fresh record settles (for ccjin: no exit 0 or 1), with the reason naming `Q/.lock`, or the error; on a ccjin team (the record rule below does not apply: its run job has no record), a run job whose exit is anything but 0 or 1, or a signal (reason `ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, a kill by signal, or a job the runner adopted after a restart)` as the runner settles it, `ccjin gave no pass or fail verdict` as the fallback's `settle_ccjin` does; 0 settles it done PASS and 1 done FAIL, by `settle_ccjin` too); a run job, one the runner started or one it adopted after a
restart, whose process is gone without a fresh record (the record's mtime not newer than `record_mtime`; reason
`process gone without a fresh record`), whatever the exit code; a run job stopped by the hang backstop whose process is gone (with its `hung:` reason);
a queued slot job whose submitter is gone; a slot job that ended as a tool fault (`wall-time` or `requeue-wait`, see
"The slot reaper"); or a start that failed. The one exception to the record rule is a job `zone-test`
answered from an existing record: the runner skips any number of leading
`--single` wait lines (`zone-test: a run is already going in this worktree; waiting for its result`) in the job's log,
with each read capped at 512 characters. The first other line decides; no later line counts, so the test's own
output cannot claim it. That line matching
`^zone-test: (PASS|FAIL|TIMEOUT) at \d\d:\d\d already recorded` (what `zone-tool test --cached` and `--single` print on a
hit, an exact one or one that restamped the record), together with a record that exists and says PASS or FAIL, makes the
job `done` with that record's result and exit, `answered: true`, and no history line. The line is checked first, so a
restamped (fresh) record is answered too. A submitter's fallback settles its own job by the same rule (zone-tool's child settles it; the submitter settles it only if the job is still `running` after the child exits). A run job
stopped by the backstop stays broken even if a record exists.
A restart settles every job from the files alone; none runs twice.

**Hang backstop.** The runner judges a run job using the shared hang settings from the job's submitted `env` only,
the environment handed to the child; the runner's own environment does not supply missing settings.
Each ticket's in-memory watch starts at its first observation and uses twice `CODETEAM_HANG_WINDOW`, so
zone-tool's own watchdog gets the first chance to record HUNG. Log size growth counts as output; CPU sampling uses
one process table per decision for all running run jobs, excluding the runner and its subtree. Only a silent,
low-CPU window stops a run job, with TERM then KILL after 10 seconds on a later decision. A restarted runner starts
a fresh watch window.

**Bounded process reads.** Buildq's process-table and command reads and the throttle's process listing use a 5-second
`ps` timeout. Runner, slot, watchdog and throttle each use a separate `Q/ps-survivor-<path>.pid` guard. A surviving
child is recorded with its pid and start second, or `-` for an unknown start; the latter uses the record's mtime as
the start bound. While that same process is alive the path starts no new `ps`. A stale or malformed record is removed
when possible; a read error leaves no survivor to check. A timeout or blocked read gives an unknown answer: a live
running slot job is left unsettled, watchdog `runs` returns false, and `busy_land_clones` treats the stage as busy for
all teams. Shared process-tree reads use the separate 10-second timeout and optional survivor guard described in the interface above, not buildq's per-path guard.

The runner skips a slot-deadline decision if `descendants` raises `ProcessError`; the slot watch uses an empty list.
If `kill_tree` raises, the runner carries on and the slot watch tries SIGTERM on the child directly. Each caught error
in these paths writes `buildq: <site>: pid <pid>: <error>` to stderr, with error whitespace collapsed.

`codeteam-throttle` does nothing below the core count's one-minute load. Otherwise it creates the queue folder, takes
a nonblocking `Q/throttle.lock`, and uses a guarded process listing to renice matching processes owned by the current
user to 15. It matches the whole command field, skips processes already at nice 15 or above, and does not overlap
another lock holder. Its launcher puts `/bin:/usr/bin:/usr/sbin:/sbin` before the inherited PATH.

**The slot reaper** (Bob, 2026-12-18, house rule 3; SPEC-branch-flow-v5.5 §28 steps 3 and 6; buildq's
slot-deadline-reaper). Every pass, the runner judges each running slot job by three settings in `queue.toml`, read
by `SlotLimits`. A team that sets none gets the defaults shown.
- **A slot job's output** is the later of its start and the modification time of `Q/<ticket>.log`. The slot client
  copies the tool's output through, on a pty when it runs on a terminal, and touches that log at most every 10 s.
- **A live child** means the tool has a child: more than one process runs under `run_tool.py`.
- **Dead slot.** A slot job with no live child and no output for `slot_silence_minutes` (20) is reaped:
  - the runner kills the tool's tree, never the job's own pid;
  - the job is requeued at the front of its class, keeping `first_started` and counting `requeued`;
  - the client waits for its turn again and reruns the tool. A queue that cannot be reached on that wait settles the
    job `broken` as tool fault `requeue-wait`, with exit 75.
- **Silent live child.** A slot job with a live child but no output for that long is left running. It is logged once
  as tool fault `silent-live-child` on the runner's stderr, which launchd writes to `run/buildq.log`.
- **Wall time.** A slot job running past its wall time, counted from its first start, settles `broken` as tool fault
  `wall-time`, with exit -9 killed by SIGKILL. Then its tool's tree is killed. The wall time is:
  - `slot_g7_wall_minutes` (180) for class `land` or `full`, or a `--full` prove;
  - `slot_wall_minutes` (90) for any other slot job.
- **A tool fault** ends as state `broken`, with a `fault` field and a reason that starts `tool fault <word>:`.
- **A gated xcodebuild** is exempt from the silence rules, because its own watch also checks CPU. Its wall time
  still applies. Run jobs keep the hang backstop above, and no wall time applies to them.

A gated xcodebuild is ended by its own watch (`bin/buildq/slot/watch_build.py`, run by `run_tool.py`, or by `xcodebuild_watch.py` for a call with no job file)
when it prints nothing and its tree's CPU stays under `CODETEAM_HANG_CPU_PCT` percent of one CPU (1 by default) for `CODETEAM_XCODEBUILD_SILENCE` seconds:
the watch writes `FAILED: <scheme>: xcodebuild printed nothing for <M.m> min (<reason>); last output: <line>` on
stderr, TERMs the tree, KILLs what survives after 10 s, and exits 124. A slot job settles itself `done` with the tool's exit when the tool ends. When its pid is gone or no longer runs its tool, the runner settles it `done` with exit `"unknown"`, only if the job file still says `running`.

**Run-job claim.** Before the runner marks a run job `running`, it exclusively creates `Q/<ticket>.claim`, containing a JSON JobClaim with its pid, host and start time. If the marker exists, the runner skips the ticket for the rest of that decision. A file error creating it is a claim fault: the job stays queued and unclaimed and is skipped for that decision. If its running-state write misses, the runner removes the marker; if starting raises while the job remains queued, it removes the marker only when its parsed claim matches the runner's pid, host and time. A successful runner settle removes the marker. Reconciliation reads a claim marker only if its filename appeared in the decision's single Q listing. A queued run job with a parsed claim naming this host and a pid no longer alive since the claim time is settled `broken` with reason `claimed by pid <pid> on <host>, which ended without running or settling the job`. An unreadable or invalid claim, a claim on another host, or a live claim is not settled by this reconciliation.

**Retention.** The runner removes a `done` or `broken` job and its `.log` once `finished` is older than `retention_hours`
(24).

**The runner's state: `Q/../queue-runner.json`** (not in Q, so every `Q/*.json` is a job). Rewritten
atomically at every decision, and every `CODETEAM_BUILDQ_TICK` while one of the decision's writes waits for `Q/.lock`;
a decision that raises writes no end-of-decision beat, and the next decision writes no wait beat. During startup queue writes, each wait beat reloads the queue configuration and swap reading and writes the heartbeat directly rather than settling through a normal runner write:
`{"pid", "beat" (epoch), "budget", "used" (sum of running costs), "swap", "swap_max", "swap_hold", "teams"}`. `teams` is
`{<team without its "team-" prefix>: {"running": n, "waiting": n}}` for every team with a running or queued job; jobs
with no team count under `"-"`, and `waiting` counts every queued job, held or not. A `beat` older than `CODETEAM_BUILDQ_STALE` (60 s) while the runner lock is held means a hung runner, and so does a held lock with no beat file once the lock is older than `CODETEAM_BUILDQ_STALE`: its age is read from the lock itself (the time the runner wrote into it, else the file's mtime), never from when a waiter started, so every waiter and `ensure_runner` agree (Coord-zonetool #41047; ADR 0172). This is the one definition: `ensure_runner` and `job wait` both use it, and `job wait` answers a hung runner as below (Coord-zonetool #39790; ADR 0170).
What each client does with a hung or missing runner:

- `codeteam-slot`: runs the build itself on any exception on the queue path, with no runner (none alive within
  `CODETEAM_BUILDQ_START_WAIT`), or with a stale beat while its job is still queued.
- `zone-tool job submit`: the same three, and the stale beat counts during `--wait` too, while the job is still queued. While a live running job it sees
  holds the worktree and port, it does not run the test: it prints `WAITING: the runner is not responding and a job is
  running in this worktree; waiting for it before running here` once and retries every tick, up to `--wait` seconds from the submit, counting all its waiting (0: no limit;
  at the limit it prints `WAITING: zone-tool job wait <ticket>` and exits 4); without `--wait` it prints `QUEUED: the runner is not
  responding and a job is running in this worktree; the job stays queued for the runner` once, then the ticket, and the job
  stays queued.
- `zone-tool job wait`: never runs the test; it starts a runner that is gone (waiting for it up to its limit at most), and on a stale beat prints
  `WAITING: the runner is not responding (last beat N s ago)` and exits 4. For a queued job whose runner it cannot start it prints
  `WAITING: the runner could not start: <why>`, then `WAITING: zone-tool job wait <ticket>`, and exits 4; a running job's wait goes on.

Each fallback is a compare-and-swap under `Q/.lock`: it marks the job `running` with `fallback: true` only while the job is
still `queued` (`zone-tool`'s also only while no live running job it sees holds its worktree and port; SPEC.md names
the one start it can miss), and a job the runner already started is the runner's (it is never run twice).

**Starting the runner.** When no runner holds the queue lock, the clients request a start. `zone-tool`
(`lib/dan/zone/start_runner.py`) and `codeteam-slot` (its own copy of `start_runner`, same rule) each start it with `start_runner(Q)`; its optional second argument `agents` defaults to
`~/Library/LaunchAgents`. They run `/bin/launchctl kickstart gui/<uid>/<label>`. `<label>` is the first of
`buildq_labels(root, Q, agents)` (`share/codeteam_buildq_labels.py`), where `root` is the client's own checkout, the one
holding its `bin/codeteam-buildq`: the `Label` of each plist, in name order, that runs that checkout's
`bin/codeteam-buildq` on Q (its `CODETEAM_QUEUE_DIR`, else `root`'s `run/queue`). The first is safe because the runner
lock lets only one runner serve Q. launchd starts the
runner in its own scheduling context, outside the client's process tree and throttled context (Q-31, swift-host-slowdown).
`zone-tool` waits for the lock and a fresh heartbeat; `codeteam-slot` waits for the lock. The runner never signals itself
or its intermediate ancestors, and does not descend through itself, when it stops a hung run job's tree. The job's
own pid is signaled even if it is an ancestor; a signal to a parent does not reach its children.

With no label and no `CODETEAM_BUILDQ_LAUNCH`, nothing is started; the reason names Q, says `no installed launchd job in
<agents> serves it`, and names `CODETEAM_BUILDQ_LAUNCH`. On codeteam-jj the installed job `com.codeteam.codeteam-jj-buildq`
(`com.bob.codeteam-jj-buildq` until creator reinstalls the team's jobs under `com.codeteam.`) serves the `run/queue` of `~/devlop/team-codeteam-jj/design/codeteam-jj`, so a client run from that checkout starts it
for that queue with no override.
A submitter falls back to running the build or test with `build queue unavailable` on stderr; `job wait` does not run it. A `ccjin` call never falls back: when the queue cannot take it, it prints `build queue unavailable (<why>); not run` on stderr, exits 1 and runs nothing. A zone-tool test or check never runs outside the queue: its fallback runs under `codeteam-slot --always` (`job submit`, below; ADR 0231).

`CODETEAM_BUILDQ_LAUNCH` selects a program in place of `/bin/launchctl` for any queue, with `CODETEAM_QUEUE_DIR` in its
environment and the arguments `kickstart`, plus `gui/<uid>/<label>` only when a label is
found; with the override and no label there is no target. `zone-tool` reads a leading `~` in it as HOME, as it reads
`CODETEAM_QUEUE_DIR`; `codeteam-slot`'s own copy of `start_runner` reads it as written.
The test seam `zone/tests/fake-launchctl` starts `$CODETEAM_BUILDQ` (default `<repo>/bin/codeteam-buildq`) in the
background, or exits 113 with `Could not find service` if it is not executable. The fake appends the runner output to `buildq.log` beside `CODETEAM_QUEUE_DIR`, or to `/dev/null` when it is unset. Only the fake reads `CODETEAM_BUILDQ`.
When a label was found, a not-loaded job (exit 113 or `Could not find service`) reports that `build-queue runner job
<label>` is not loaded in launchd, and `Bob installs it: launchctl bootstrap gui/<uid> <agents>/<label>.plist`.
Another exit, or a not-loaded answer to a kickstart with no target, reports `cannot start the runner: <command> exited
<rc>: <output>`.
`codeteam-land` reads the label from the installed launchd plists by the same rule: the `Label` of each plist in name
order that runs this checkout's `bin/codeteam-buildq` on the queue (`share/codeteam_buildq_labels.py`,
`buildq_labels`).

**`queue.toml`** (all keys optional; unknown keys such as `load_max` are ignored): `budget` (6; else `CODETEAM_BUILD_BUDGET`),
`swap_max` (0.9), `retention_hours` (24), `slot_cost` (1), `ccjin_slots` (2 concurrent Jin runs across all teams), `land_jobs` (6: a `land` job's least
`CODETEAM_BUILD_JOBS`, whatever the budget gives), and per class `[classes.<c>] guaranteed`, `ceiling` (0 means no ceiling):
`full` 1/1, `post` 1/2, `pre` 1/2, `dev` 1/0. Each key is read on its own: a value of the wrong type or not finite
(`budget = "x"`, `classes = 3`), a whole number too big for a float (a 400-digit integer), or bad TOML, gives that key its
default. A job file that is not JSON or lacks a key the
runner indexes (`ticket`, `kind`, `class`, `state`, `key`, `command`, `submitted`; a run job also `tool`, `env` and `record`,
in every state; a slot job `tool`; and `ticket` must equal the file name) is skipped by the runner and left as it
is. The runner lists and reads Q once per decision and keeps what it wrote in that snapshot, so a job submitted during a
decision is seen at the next (one tick later).

The runner sets `CODETEAM_BUILD_JOBS` for a run to `max(2, ceil(cost × cores / budget))`, raised to `land_jobs` for a `land` job, replacing any caller value. The shared buildq function `dan.buildq.runner.build_jobs.build_jobs(ports, q, job, cores, *, conf=None)` returns this number without starting a runner: it reads the queue configuration and prices a job without a cost as the runner does. An unticketed run (`job` is `None`) has cost 1 and no land floor; missing or zero cores uses 8.

zonetool's stand-in queue runner (`dan.testing.zone.QueueRunner.tick`) fills each job's `env_dropped` names from the
runner env through `dan.model.job_child_env`, as buildq's runner does.

**`zone-tool job`** (run from inside a worktree):

- `job submit [--class land|full|post|pre|dev] [--wait SECONDS|auto] [--key T] [--salt T] [--scope DIR] [--timeout S] [--cached]
  [--single] -- <command>`: queues `zone-tool test` with those options (class as requested, default `dev`; an unknown class exits 2).
  Without `--wait` it prints the ticket alone on one line and exits 0. With `--cached` or `--single`, a record that
  answers is printed as `zone-tool test --cached` prints it, and no job is written (exit 0 without `--wait`; with it, 0 for
  a PASS and 1 otherwise). With `--single`, a queued or running job with the same worktree, key, salt and command answers
  with its ticket; a submit racing an identical one may write its own job (tree_busy serializes the two, and
  `--single` answers the second from the first's record). A test-guard refusal exits 5 whether or not `--wait` is given,
  except a type-check that could not run (the check command exited 5), which exits 7 (COULD_NOT_RUN) the same way,
  with REFUSED on stdout and nothing queued; for a damaged or unreadable guard file the refusal names the file, which is
  left unchanged, and no check runs. A request folder's non-unit-group run of a folder or the lane's whole set (`whole_set_refused`, under `zone-tool test` above; target `--scope DIR`, else the lane's zone) exits 5 the same way: REFUSED on stderr, nothing widened, queued, locked or recorded. `--wait S` then waits like `job wait`: exit 0 when the test
  passed, 1 when it ran and did not (never 3 or
  4), 4 still waiting (last line `WAITING: zone-tool job wait <ticket>`), 3 broken, except that on a ccjin team a job settled broken with exit 8 (no check at its level) exits 8; `--wait 0` waits with no limit. On a ccjin team, when `zone-tool job submit` exits 8 (NO_CHECKS: the run selects no check at its level), it prints `zone-test: SKIPPED (no check at this level)` as its last line, on its own line. Through `make zone-test-one`, make reports Error 8 and exits 2, and this line is how a caller that sees only make's exit tells no check from a failure. No other exit prints it, and neither does an exit 8 on a team that is not ccjin. The text is a contract with land, never reworded. Land's `step_outcome` records a step whose command exits 8 as `SKIPPED` and does not read this line. A running job whose process is gone is answered as `job wait` says below (a zombie counts as gone), whatever the deadline: broken exits 3, and a fresh record makes it done, so the submit exits 0, or 1 for a FAIL record; zone-tool never writes the job file. When the runner cannot start while the job is queued, a `--wait S` wait goes on restarting it until its deadline, and `--wait 0` runs the test here (the fallback below).
  Inside a running job (`CODETEAM_BUILDQ_TICKET` set, also a zone-tool fallback run's child, which has it set to its ticket) it runs `zone-tool test` in-process, with no job file. Otherwise
  a request folder first goes to `widen_request` (below), whose own rules decide (no `CODETEAM_MANIFEST`, `CODETEAM_LANDING=1` and a `CODETEAM_BUILDQ_TICKET` that the held-ticket check verifies skip it, and a ticket that
fails the check skips nothing; a Wuji request folder (one with a land record) is widened only when its widen record says it may be missing paths (its own files, the manifest's digest or its commit changed since the last widen that succeeded) and `folder-widen --check` does not say nothing is missing; any other git folder is widened on every call). When the
  queue is unavailable (any exception on the queue path, no runner, or a stale beat while the job is still queued,
  during `--wait` too) it prints `zone-tool: build queue unavailable (<why>); running the test here` on stderr and runs
  the test itself (once no live running job it sees holds its worktree and port, as above), after marking its job `running` with `fallback: true`, `started` and `record_mtime` (only while still
  `queued`; a job the runner already started carries on as a wait). With a ticket it runs the test in a detached child in its own session (killing the client or its process group does not stop it; the job's `pid` becomes the child's); the child writes the output to the job's log and settles the job; the client waits, settles only if still `running`, then prints the log, then
  the `zone-tool: queued N s, ran M s (job <ticket>)` line and the summary, as `job wait` prints a done job. With no ticket the test runs in a child of the client, its output written through. A fallback whose test was answered from an existing record (`--cached` or `--single`) is settled
  `answered` by the runner's rule (States, above), with no ran line and the summary `answered from record`.
  A fallback claim uses an exclusive `Q/<ticket>.claim` marker. An existing marker prevents another claim; if creating it raises an OS error, zone-tool logs the claim fault and attempts the claim under `Q/.lock`. Cancellation reads and updates the job under one queue lock: a claimed queued run is settled broken with reason and exit reason `cancelled` and exit `unknown`, and its stop is written. A job with `fallback: true`, or a non-running job with a claim marker, is treated as a fallback claim; a running job with only a marker is treated as a runner job for signaling. The fallback child also recognizes its own ticket regardless of job state, so it watches for a stop even if marker creation failed and the queue lock stalled. Every queued cancellation writes the stop, including when no marker exists; if the runner also started that job, the fallback run can stop itself as well.
  When a zone-tool queue write gives up waiting for `Q/.lock`, it reports the purpose and outcome through `ZoneRules.lock_wait_fault`, without a traceback. A stalled cancel prints `<ticket>: the cancel could not be recorded (the queue lock could not be taken); left as it is` and exits 7. A stalled job update is not written and returns the distinct falsy `STALLED` sentinel; `None` still means the job is missing or its state did not match. If the fallback claim stalls, the job stays queued while the test runs here; the runner can also start it. A fallback settle attempts a write only while the observed state is queued or running, conditioned on that state still matching under the lock. If the settle stalls, it prints the job log without a queue verdict or `zone-test` line. If the state changed before the write, it rereads the job and prints the settled job as held by the queue; if it is missing or still unsettled, it prints the run's return-code summary instead. A stalled attempt to clear the submitter leaves it unchanged.
  **The fallback run is never unqueued** (Orc-Dan #48971, from zonetool's zone-test-one-all-slotted; creator, 12-23:
  "no unslotted fallback"; ADR 0231). The child, with a ticket or without, runs under `codeteam-slot --always`, which
  takes an allocation of its own from the queue, so the test runs only once the queue serves it. The fallback's spawn
  drops `CODETEAM_BUILDQ_TICKET` from the child's environment, so the slot does not take the fallback's own claim as
  a held turn. When the slot exits 7, 2 or 4 with its `ccdan slot: ` line, the test did not run: zone-tool prints
  `zone-tool: the fallback run got no build slot (codeteam-slot exited <N>): <line>; it did not run`, settles a
  ticketed job broken with that line as its reason, and exits 7. When `codeteam-slot` is not found, or the child cannot
  start, nothing runs: the job settles broken with exit 2 and the line naming why, and zone-tool exits 2. The test is
  never run in the submitting process. So with the runner down and not restartable, a submit exits 7 and nothing
  runs outside the queue.
  A submit that waits and runs out (exit 4, WAITING), whether in its own wait or while running here is held by a busy
  tree, clears its own pid from the queued job's `submitter` before it exits, so the runner never settles that job
  broken.
  `--wait auto` waits `BASH_DEFAULT_TIMEOUT_MS` / 1000
  less 60 seconds when that variable is set (1740 in a codeteam session), at least 30, else 100.
- `job wait <ticket> [--max SECONDS]` (default: as `--wait auto`, the shell limit less 60 s, at least 30 s, else 100 s): exit 0 DONE (prints the job's log, then, for a job that ran,
  `zone-tool: queued N s, ran M s (job <ticket>)` (D433; `(job <ticket>, build B s)` when the job's record holds a
  numeric `build_seconds`, D585), then `zone-test: <result> (exit N[, <exit_reason>])[; record <path>]`, with `; answered from record <path>` for an `answered` job and no record clause when `record` is null; a job with a non-null `exit_reason` shows it after the code, `(exit -9, killed by SIGKILL)`; a FAIL is still 0; `<result>` is `BROKEN` for a broken job with no result), 4 WAITING
  (`WAITING: queued, number N in class C, estimated start HH:MM` or `unknown`, with `, held: <hold>` added when
  `hold` is set, or `WAITING: running for M min`;
  then `WAITING: zone-tool job wait <ticket>`; for a queued job whose runner cannot be started, `WAITING: the runner could not start: <why>` and then that line),
  3 BROKEN: one line `BROKEN: <reason> (exit N[, <exit_reason>])`, the job's exit as its record holds it (a job broken on exit 8 still gives 3).
  A running job whose process is gone (a zombie counts as gone), or whose pid is null while no runner serves the queue, is answered by the wait whatever `--max`:
  at once when the runner is hung (it holds its lock and has not beaten within `CODETEAM_BUILDQ_STALE`) and the job is not a fallback, else after
  `CODETEAM_BUILDQ_GONE_GRACE` seconds gone. A null pid is never answered while a runner serves the queue and beats. The job file is not written.
  A fresh record (newer than `record_mtime`) makes a job with a pid done (exit 0, as a done job prints) unless it is stopped or a ccjin job. Otherwise the line is
  `BROKEN: <reason> (exit unknown, the runner adopted the job after a restart and could not collect its exit)`, where `<reason>` is the one the runner settles that job with
  (the list under States, above): `the runner stopped before it started this job` for a null pid; the job's own `hung:` reason for a stopped job;
  `ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, a kill by signal, or a job the runner adopted after a restart)` for a ccjin job; else `process gone without a fresh record`.
  2 no such ticket. A wait that finds the
  runner dead starts it again; on a stale beat it prints `WAITING: the runner is not responding (last beat N s ago)` and
  exits 4. It never runs the test.
- `job wait-all --since EPOCH --max SECONDS|auto <ticket|exit>...`: watches the tickets together under the deadline
  `EPOCH` plus the limit (`auto` as for `job submit --wait auto`, `0` for no limit). An item is a ticket or an
  already-known numeric exit. Each ticket is read at least once; a settled nonzero exit other than 4 ends the wait
  without stopping the jobs. Otherwise it ends when all watched tickets settle or the deadline passes. An answer of
  4 is waiting, including a queued job no runner will take. It prints settled ticket output in item order, then waiting
  output in item order; duplicate tickets print once. The exit is the first settled nonzero exit in item order, else
  4 if anything waits, else 0. A usage error exits 2.
- `job status [<ticket>]`: exit 0. First line `budget <used>/<budget> swap <s>/<max>[ HOLD dev]`
  (`runner: not running` without a runner), then one line per queued and running job (with a ticket: that job in any
  state): `<ticket> <class> <state> <team|-> <session|-> <worktree|-> cost=<c> <queued N s|running N s|done exit N[ (<exit_reason>)]|broken: why>`, then ` guarantee=<g>` when the job file has a `guarantee`.

**zone.mk.** `make zone-test` submits class `$(or $(CLASS),full)`, `make zone-test-one` class `$(or $(CLASS),dev)`, each with
`--wait $(ZONE_JOB_WAIT)`. `ZONE_JOB_WAIT` is `auto` by default: the session's own shell limit minus a minute (1740 s
where `BASH_DEFAULT_TIMEOUT_MS` is 1800000, never under 30 s), else 100 s for Claude Code's default 120 s limit. A job
still waiting then makes make fail with zone-tool's exit 4 (make reports "Error 4") and print
`WAITING: zone-tool job wait <ticket>`; `ZONE_JOB_WAIT=0` waits until the job is done (gates and scripts). When zone-tool returns its no-check code on a ccjin team, `make zone-test-one` ends zone-tool's output with the line `zone-test: SKIPPED (no check at this level)` (printed by `zone-tool job submit`, not by zone.mk; see `job submit` above) and keeps zone-tool's exit, so make reports Error 8 and exits 2.
The default `ZONE_TEST` runs `test-one` for both `$(ZONE)` and `$(ZONE)/rust`, even when the first fails, and shows each directory's output. For each failure it prints `zone-test: <dir> exit <n>`; the job exits with the first failing directory's code, or zero if both pass. Make itself exits 2 for a failed recipe; the underlying code is carried by that line and the job's exit, not make's process exit. The default requests a final `zone-test-exit <n>` stdout line from each `test-one`, uses its numeric code and removes the line from displayed output; without it, the sub-make's exit is used. zone.mk's `test-one` supplies this line when requested, preserving the underlying `zone-tool test-one` code; a repository's own `test-one` can do the same. Make's `Error N` text is not parsed. A team can override `ZONE_TEST`.
When `make zone-test-one` fans out over a kit's crates (`zone-tool kit-crates`; no `ZONE_TEST_ONE_NO_FANOUT`,
`SWIFT_TEST_ARGS`, `CARGO_TEST_ARGS` or `PYTEST_ARGS`), each child runs the team command with its own crate as `DIR`,
not the parent's `DIR`. Its exit comes from the parent's job and each crate's, in that order. A settled non-zero exit (a FAIL's 1, a broken 3, a no-check 8) outranks a job still waiting: make takes the
first settled non-zero exit in order, and only when none settled non-zero does a waiting job's 4 become make's exit
(ADR 0265). A settled parent's verdict is its own exit. Every `WAITING: zone-tool job wait <ticket>` line still
prints, after all settled output, so the caller can wait for those jobs.
The fan-out waits on its jobs through `zone-tool job wait-all`, under one deadline. It returns as soon as any job
settles non-zero (1, 2, 3 or 8), without waiting out the others: it reads each other job once, prints a settled
job's output, and prints a WAITING line for each job still waiting. The jobs themselves run on; only the wait ends.
With no settled non-zero exit, it returns when every watched job has settled or the deadline passes (ADR 0265 amendment 1).
A job whose own wait answers 4 before the deadline is not watched: the runner is not responding or could not start,
or the job is gone and its grace has not run out. That job counts as still waiting, and its WAITING lines print, so
the caller collects it later with `zone-tool job wait <ticket>`. Watching it would hold the fan-out to the deadline
(`ZONE_JOB_WAIT`, 1740 s in a session) on a job no runner will take (ADR 0265 amendment 2).
`make zone-test-one` passes its DIR as `--scope`, so a DIR `placeholder_only` accepts records NO TESTS without running
the repo's `test-one` (`zone-tool test`'s `--scope`, above). A DIR of more than one word is refused, exit 2, nothing
submitted. `zone-tool test-one` refuses a DIR holding a comma that is not an existing path the same way: exit 2, one stderr line naming each part to run on its own, nothing run; under `zone-tool test` that exit records FAIL. Next, a request folder's non-unit-group run of a folder or the lane's whole set (`whole_set_refused`, under `zone-tool test` above; target DIR, a file allowed) is refused: REFUSED on stderr, exit 5, nothing run.
`zone-tool test-one` gives its children `CODETEAM_TEST_GROUP` set to the run's group (`CODETEAM_TEST_GROUP`, else
`GROUP`, else `unit`), so `GROUP=integration` alone reaches the tests too; `CODETEAM_TEST_GROUP`'s non-unit value adds
` test-group=<group>` to the `zone-test-one` record key, separate from `GROUP`'s ` group=<group>` term. With kinds by name (zone.mk's own test-one), a `DIR` that is an existing `.py` or `.sh` file of another named kind is keyed ` test-group=<kind>` alone (nothing for `unit`; a `GROUP` term is left out). Unset or
`unit` keeps the existing key (except where the path fixes the group, below), and a pass in one group cannot satisfy
another group's whole-run retry guard.

**A path that fixes its group** (a team without Jin). The rule that the path decides the group, from kinds mode, applies
in every mode; kinds mode keeps zone.mk's file-kind rule. A folder DIR under the repo's top-level `tests/` whose path
names `integration` or `validation` (its deepest kind folder) runs in that group, and its record key gains
` test-group=<group>`, when `CODETEAM_TEST_GROUP` and `GROUP` are both unset. With either set, a folder DIR runs in the
requested group and records it, and is never refused for its path. A `.py` or `.sh` file DIR takes its folder's
`integration` or `validation` kind under any path, and in a repo with its own test-one (a GNUmakefile, makefile or
Makefile at the root) a Rust target folder `<crate>/tests/<target>` (one holding a `.rs` file), or `<crate>/tests`
holding one, takes `integration`. With the group unset, the run's `CODETEAM_TEST_GROUP` and `GROUP` are set to that
group and the key gains ` test-group=<group>`. A group set to another group refuses such a file
(`belongs to <group> by its path`) or Rust target, and such a repo's `.rs` file under a Rust target is also refused with
the group unset or `unit`: exit 5, the command never starts, no record answers it, and the record is REFUSED with that
line (its group is the path's when none was set). A Rust target folder is a folder, so a request folder refuses it as a
whole folder; the by-file form is its `.rs` file with `GROUP=integration`.
**A declared Rust module file** (creator #61316, #61435; ADR 0285). One exception to that refusal, opt-in and narrow.
A team whose repo's own test-one runs Rust module files declares it with `[env] CODETEAM_TEST_ONE_RUST_MODULES = "1"`
in its manifest; it is on only at exactly `1`, and creator sets it only once the deployed zone-tool and the repo's
test-one both support it. In such a repo, with the group unset, a module file DIR passes the gate as group
`integration`, the run's group is set to it and the key gains ` test-group=integration`, and the file goes to the
repo's test-one. A module file is a `.rs` at any depth under `<crate>/tests/<target>/` whose target root is
`tests/<target>/main.rs` or a sibling `tests/<target>.rs`, every path segment an identifier, and which is not the
top-level `main.rs` or `mod.rs` of `tests/<target>/` and not a `[[test]]` root.
- **Exact selection.** The repo's test-one runs only the tests that module holds, nothing wider: not the whole
  target and not the crate.
- **Empty selection is refused.** A run that selects no test (test-one's `<dir>: no tests`, or a cargo run that ran
  none) is a failure, never a pass, and no record answers it as passed.
- **The default is unchanged.** Without the key, with any other value, with a group set to another group or
  `unit`, through zone-tool's own test-one, or for a file that fails the module test above, the refusal stands as
  written.
A `ZONE_TEST_ONE_CMD` other than zone.mk's default (`ZONE_TEST_ONE_DEFAULT_CMD`) adds ` cmd=<first 12 hex of the sha256 of the
expanded command>` after the group terms and before the `env:` words, so each command keeps its own record, log and lock;
the default adds nothing. The whole-run guard's unlock and its clearing lines compare no command (cmd= is not a group word), so a
pass that clears it (the test-record `result` row) may come from any command in the same groups, and the clearing lines run with the session's `ZONE_TEST_ONE_CMD`.
`CODETEAM_KINDS_BY_NAME=1` (exactly `1` after stripping) makes `test-one` run only the tests named the group (D494)
and adds ` env:CODETEAM_KINDS_BY_NAME=1` once to the `zone-test-one` key and `zone-test`'s salt, also when
`ZONE_TEST_KEY_VARS` lists it; its records carry `"kinds": "by-name"` and answer only runs with it on, other records
only runs with it off.
In that mode a planned pytest file whose folder names a kind other than the run's group (`folder_kind` in
`share/codeteam_folder_kind.py`: its deepest `unit`, `integration` or `validation` folder) does not run (except, in a repo with no makefile of its own and with this mode on, `make zone-test-one DIR=<that file>` alone, for an existing `.py` or `.sh` file: zone.mk then runs it with `CODETEAM_TEST_GROUP=<its kind>` and keys it `test-group=<kind>` in place of the run's group words), and neither
does a `.sh` file, found in a tests folder, owned or given as DIR, whose `shell_test_kind` is another kind (its folder's,
else `unit`; none, so it runs in every group, when it expands `$CODETEAM_TEST_GROUP` or `$GROUP`). A script or `.sh`
file directly in a repo test folder runs only in that folder's group when found or owned, with or without this mode,
and in any group when given as DIR (except that a file under an `integration` or `validation` folder takes that folder's group, above). Such a `.py` file (not `conftest.py` or `__init__.py`) runs under pytest when it has test functions and no `__main__` or top-level `sys.exit`/`raise SystemExit` (`_runs_under_pytest`, the rule of orc's jin loops). It runs as `python3 FILE` when it has a `__main__` or a top-level `sys.exit`/`raise SystemExit`, or when it has a top-level `assert` and no test function. A file with test functions and a top-level `assert` runs under pytest, which runs the assert at import and the test functions too; `python3 FILE` would never call the test functions (land #50366; ADR 0246). One with no test function and none of those is a helper module (`is_helper_module`; zonetool 79783fdfb, ADR 0225): it gets no leg in any group, whether found, owned or given as DIR, the run lists it skipped as `helper`, and test-one prints `<file> is a helper module (no test function, no __main__); no run`. An unreadable file is not a helper. A top-level `assert` is a check that runs when the file runs, so a file holding one is a script, never a helper. The same three-way reading (pytest, `python3 FILE`, or helper with no leg) also applies to an unowned `.py` given as DIR from a folder that is not a kind folder. With or without this mode, an owned pytest file or folder (a
`CODETEAM_OWNS` entry of a `DIR=.` run) whose kind (`folder_kind`; for a folder, its own kind) is a named kind other
than the run's group does not run either: each of its pytest test files is skipped with that kind. The run lists each skipped file in a `skipped N test file(s) in <folder>: the
<kind> group's, and this run is <group>; run them with CODETEAM_TEST_GROUP=<kind>` line. A `make zone-test-one` of one such file as DIR sets that variable itself; with `CODETEAM_TEST_GROUP` on make's command line it is refused (exit 2, nothing submitted) with the environment spelling to use. For a folder run whose own
folder names no kind (in this mode, and an owned folder of a `DIR=.` run with or without it), pytest gets `--ignore=<folder>` for every folder below it that starts another kind's tests, so it never collects them; a folder of this group's tests under such
an ignored folder runs as a leg of its own. In a non-unit run, a folder that holds unnamed test files and this group's
tests splits into legs: the folder itself, also ignoring this group's folders, so it collects only the unnamed files
(with this mode, the kinds plugin's unit probe gets the same `--ignore` words and re-collects only those); then each folder of this
group's tests as a leg of its own, which holds no unnamed items and so has no probe. Every pytest leg of the run
shares the `--ignore` words; pytest never applies `--ignore` to a leg's own path arguments. A unit run is never split:
it never probes. With this mode, in a non-unit run the unnamed files are still collected twice, by their leg and by the plugin's probe.
Every pytest command `test-one` runs is `<py> -m pytest -q -p no:cacheprovider --durations=0 --durations-min=0
--rootdir=. <kinds plugin words> <PYTEST_ADDOPTS words> <--ignore words> <PYTEST_ARGS words> <paths>`. `--rootdir=.`
sets every leg's rootdir to the repo root (a `--rootdir` in `PYTEST_ARGS` or `PYTEST_ADDOPTS` comes later and wins),
whatever config files appear, so nodeids are repo-relative; the record's `file_seconds` and `test_seconds` (test
records, above) are read from the durations lines.
`PYTEST_ARGS` and `PYTEST_ADDOPTS`, when non-empty after stripping whitespace, append ` pytest=<value>` and
` pytest-addopts=<value>` before the group terms; unset, empty or whitespace-only values leave the key unchanged.
For a Swift package DIR and no pytest arguments, `zone-tool test-one` takes `SWIFT_TEST_ARGS="--filter Suite"`
to run only that suite. It reads literal test targets from `Package.swift` and looks for the suite declaration
in their Swift sources. Each matching unit or integration target gets its own target-qualified filter with
`GROUP` and `CODETEAM_TEST_GROUP` set for that child. If neither group runs a test, a successful but empty
selection prints `test-one: <DIR>: the filter selected no test` and exits 6.
`PYTEST_ARGS` can reach a repo Makefile's `test-one`; zone.mk's own narrows its run by it, and a value shlex cannot
split is refused (exit 2). When some of its words name pytest files (a word whose path part before any `::` is an
existing `.py` file, of any name, whose path resolves inside the repo root), DIR is still checked but nothing is
planned: the run, in the run's group, runs those files, each file and `::` part once, in the order given, with the other words, as
planned files run (two spellings of one file and `::` part, such as `pkg/t.py` and `./pkg/t.py`, are one: the first
runs and the others are passed to pytest nowhere): one pytest process per folder's files (with `--continue-on-collection-errors` for two or more), so a
`FAIL` line names the files that failed; a word with a `::` part is a process of its own. When any named file's group (`folder_kind`, `unit` for none) is not the run's,
the run is refused: exit 2, with one stderr line naming each such file, its group and `run them with
CODETEAM_TEST_GROUP=<group>`. Otherwise its words join each pytest command before the test
paths, and while it is non-blank the scripts and `.sh` files do not run. An exported
`PYTEST_ADDOPTS` reaches zone.mk's pytest as command-line options, not the scripts' environment; a repo Makefile controls whether it reaches pytest there. The labels distinguish these from
unlabelled SWIFT/CARGO terms, with two accepted collision limits: values containing label words can still collide,
and `zone-tool job submit` collapses whitespace in `--key`, so values differing only in inner whitespace share a record.
Either variable with a non-whitespace value makes the key a filtered run for zone-tool's whole-run guard: `_key_parts` treats any word
after `one DIR` other than `owns=`, `group=`, `test-group=`, `cmd=` or `env:` metadata as a filter.

**zone-check.** `make zone-check DIR=<path>` runs `zone-tool check --all-groups <DIR>` when neither `GROUP` nor
`TARGET` is on make's command line, else `zone-tool check <DIR>`. It is the type-check also used by the test
submission guard. The guard skips it for joined jobs, build-queue tickets and landings, as well as recorded answers.
It uses the manifest's `ZONE_CHECK_CMD` if set, else the product Makefile's `check` target if present, else no check.
The check runs under `codeteam-slot --always`, or in place under a held ticket that the held-ticket check verifies, and
never outside the queue (ADR 0231). When the slot exits 7, 2 or 4 with its `ccdan slot: ` line, the check did not run:
zone-tool prints that line and `zone-check: the type check got no build slot (codeteam-slot exited <N>); it did not
run`, records nothing and exits 7. When `codeteam-slot` is not found, nothing runs and zone-tool exits 2 naming the
tool fault.
`ZONE_CHECK_GROUP_BLIND=1` (default unset) in a team's manifest env declares that its `ZONE_CHECK_CMD` does not read `GROUP`;
it is honoured only when `ZONE_CHECK_CMD` is set and no `TARGET` is given.
`ZONE_CHECK=0` turns it off. `zone-tool check` exits 0 when the check is clean or the team has none, 1 when it fails,
and 7 (COULD_NOT_RUN) when the check command exits 5 (it could not run); it then prints the verdict lines and
`zone-check: could not run (<command>)`.

A `TARGET=<rustup triple>` on the make command line (`make zone-check DIR=<crate> TARGET=x86_64-unknown-linux-gnu`),
with `DIR` a crate, makes that call a cross check: `<zone-tool's checkout>/bin/cargo check
--manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`, run at the repo root through the build queue
(`bin/cargo` execs `codeteam-slot`). Like the type check, it never runs outside the queue (ADR 0231): on a queue
fault the call exits 7 with its `ccdan slot: ` line and nothing runs, where the gated cargo form would fall back.
`--always` refuses `cargo`, so zone-tool sets `CODETEAM_SLOT_NO_FALLBACK=1` on the cross check command (buildq
990ed7b2e, zonetool 173c23a3d). The call keeps the gated cargo form, `CODETEAM_JOBS_PER_SLOT`, `CARGO_INCREMENTAL`
and a held ticket, and takes no fallback: a queue fault exits 7 with one `ccdan slot: ` line, and nothing runs.
It replaces `ZONE_CHECK_CMD` and `make check` for that call, with no `CODETEAM_OWNS` path expansion; `ZONE_CHECK=0`
still turns it off. Its stored result's scope gains ` target=<triple>` after any ` group=` part, so a cross check's
clean result never answers a native check or another triple. Only a command-line `TARGET` counts: zone.mk passes it
to `zone-tool check` as `ZONE_CHECK_TARGET` (empty otherwise), and `zone-tool check` reads only `ZONE_CHECK_TARGET`,
never the environment's `TARGET`, so a `TARGET` in the environment (one land's, or any process's) changes nothing.
The pre-test check in `job submit` never uses `TARGET`.
`--all-groups` with no target runs the check with `GROUP` removed from its environment, so the product's `make check`
compiles every group the package has a test folder for. Its clean result is kept under the scope ` group=all`. With `ZONE_CHECK_GROUP_BLIND=1`, `ZONE_CHECK_CMD` set and no
`TARGET`, it is kept under the DIR's scope with no ` group=` part, which the unit and other-group checks of that DIR share,
so the pre-test check on the unchanged tree is answered from it and the command runs once. Any other value, or no
`ZONE_CHECK_CMD` (the `make check` fallback), keeps both scopes. A
`GROUP` or `CODETEAM_TEST_GROUP` in the environment doesn't change this, and with a `TARGET`, `--all-groups` changes
nothing.

**Request folder widen.** Before the check, and before `job submit` queues its test, zone-tool hands the request folder to `widen_request`, whose own rules decide:
`lib/dan/zone/widen_request.py` `widen_request` runs `codeteam-land <CODETEAM_MANIFEST> folder-widen <folder
name> --tree <root>` and prints its stdout as is; its stderr passes straight through as it is written. It is skipped for a root with no `.git` entry, for a Wuji request folder (one with a land record) whose widen record matches the folder as it is now (`widen_needed` is False) or whose `folder-widen --check` exits 0 (no record is written then; one is written only after a widen that exits 0), without `CODETEAM_MANIFEST`, when the manifest cannot be read,
under `CODETEAM_LANDING=1` and inside a build-queue job whose ticket verifies: `CODETEAM_BUILDQ_TICKET` is set and
the held-ticket check (build-queue.md "Inheriting") passes on it. When a named running non-slot job has no pid yet and its runner is alive, zone-tool's held-ticket check waits up to `CODETEAM_BUILDQ_START_WAIT` for the pid before deciding whether the ticket verifies. A ticket variable alone, empty or naming a job that
fails the check, skips nothing, and the folder is widened as for any other call (ADR 0228). A Wuji request with a widen record path takes `<gitdir>/codeteam-widen.json.lock` around the state recheck, check, widen and record write. A waiter rechecks after acquiring the lock and skips the check and widen if the record is now current. Ordinary checkouts take no widen lock. If the lock cannot be made it prints `zone-tool: request folder not widened: <error>` and the check and widen run without the lock. Best effort: a failed widen then prints one stderr line `zone-tool: request folder not widened: exit N (the widen's stderr is above)` (or the OSError text when the child cannot start), and the check or submit goes on. An unknown `[land] history` in the manifest raises
`JjError` before the widen starts, not a stderr line. If the widen lock reaches its deadline, zone-tool reports `widen lock held past its deadline; widen record not written` on stderr, still attempts a needed widen, and does not write the widen record without the lock.

With `ZONE_CHECK_CMD`, DIR's paths are separate arguments: the command runs as
`sh -c '<ZONE_CHECK_CMD> "$@"' zone-check <paths...>`. `ZONE_CHECK_CMD` must accept a list of path arguments after it;
`bin/py-syntax-check` takes paths, compiles the tracked and the untracked, not-ignored `.py` files under them, and skips a tracked path no longer on disk. Paths are never pasted into the command
string. A `DIR` resolving to the repo root (`.` or `./`) means the lane's owned paths: each `CODETEAM_OWNS` entry
glob-expanded from the root, as for `test-one`. With no non-empty `CODETEAM_OWNS` entries the command gets no arguments;
`bin/py-syntax-check` then checks the whole repo. When non-empty entries match nothing, the check is clean without
running. Any other `DIR` is passed as given. The `make check` fallback gets no argument, since make would treat it as a
target; it sees `DIR` through the environment. Either kind of check also gets `GROUP` there, except under `--all-groups` with no target, which gets none: the caller's, else the
run's group (`unit` unless `CODETEAM_TEST_GROUP` or `GROUP` says otherwise). A direct `zone-tool check` (land's compile
step) and the pre-test check in `job submit` pass that `GROUP`. The command or Makefile determines what is
actually checked. A stock linter can be the command if it takes the path arguments (one that works per crate or package
maps the paths itself); a finding (any non-zero exit but 5) fails the check, so the test run is refused.

**In a request folder** (a Wuji request folder, with `ZONE_CHECK_CMD` set and no `TARGET`; Orc-Dan #46084, ADR 0202),
the check judges the request, not the DIR:
- **HEAD clean:** the command gets the request's own committed changed files as its path arguments, plus
  `--wo <request>`, in place of DIR's paths. `CODETEAM_OWNS` is not expanded. The files are
  `git diff --name-only <base> HEAD`, with deletions dropped. Land's `tool-check` checks them and records the pass.
  Every program in a compound command, such as a syntax check before `tool-check`, sees the same real files (creator
  #46148). With no committed change, the command gets `--wo <request>` alone, and land's `tool-check` passes it with no
  `cctao` run.
- **Uncommitted edits:** the command gets DIR's paths as above, plus `--wo <request>`.
- **The request's base** is the zone guard's: the merge-base with `zone/<lane>`, raised to the Wuji record's `base`
  (above, under the guard's changed paths).
- **The kept result.** It is kept under one scope for the whole folder (`.` plus `CODETEAM_OWNS` and the group part),
  whatever the DIR. The row also holds the base and `cctao --version`. It is reused only when the tree, command,
  checker, clean HEAD, base and version all match. So many DIRs on one unchanged request run the check once, and an
  uncommitted edit always runs it.
- **A base or `cctao` version that cannot be read** gives DIR's paths plus `--wo`, and that result is never reused.
- **Unchanged here:** outside request folders, the `make check` fallback and a `TARGET` cross check.
- **No silent pass.** A syntax error in a changed file fails the request-folder check, whatever the team's command
  (aimodel's `py-syntax-check "$@" && … tool-check` included). A regression test proves it with `--wo`.

A check that exits 5 could not run: that is not a failure of the code, no check result is kept, and `job submit`
refuses with REFUSED on stdout (the text says "could not run") and exit 7 (COULD_NOT_RUN), the check's verdict lines
shown, to be submitted again once the check can run. land's `tool-check` exits 5 when `cctao` (or `check_command`)
exited 5, so a `ZONE_CHECK_CMD` ending in it leads zone-tool to exit 7; its exit 2 (any other could-not-run cause) fails the check, as any other non-zero exit does.

The check prints its verdict, not its output: the last non-empty line of stdout, then of stderr, then
`zone-check: full output: <path>`. The path is `codeteam-check-output.txt` in the worktree's git dir, holding stdout then
stderr and rewritten on each run of the command.

The latest result is stored in the worktree's git dir (`codeteam-test-guards.json`), keyed by tree hash, normalized
`DIR` and the command run (`ZONE_CHECK_CMD` with its paths, or `make --no-print-directory check`), plus `CODETEAM_OWNS`
at the root, plus ` group=<group>` when the run's group is not `unit` (` group=all` for `--all-groups` with no target; neither part when `ZONE_CHECK_GROUP_BLIND=1` with `ZONE_CHECK_CMD` set and no target) and ` target=<triple>` for a cross check. It also stores the checker: a digest of the check's shell text (for `make check`, what `make -n check` prints) and of every file its words name, except output-redirect targets (each file once, by its path, contents and committed git repo tree; a word with no slash names both the file in the check's directory and the PATH program; a word with `=` also names its value; a file that cannot be read gives a fixed marker; a word that names no file adds nothing). Not covered: a program reached only through a variable at run time or a path relative to a `cd`, imports from outside a file's repo, uncommitted edits to imported modules, a program a named file starts, a module run with -m, a toolchain behind a proxy (rustup's cargo) beyond the cross check's `rustc -vV`, a quoted path with a space in a text shlex cannot split, a glob or `~` word (joined to the check's directory literally, never expanded), and a heredoc body holding a quote (its quote characters are read as quotes). For a `TARGET` cross check the digest also covers the toolchain `rustc -vV` reports. A stored result without a command or without a checker is not reused. Only a clean result is reused, and only for the same tree, scope, command and checker; a check on another tree drops it, and a check of the same scope with another command or checker replaces it. As with
every zone target, `DIR` values containing whitespace or `;` are not supported.

**Environment knobs** (defaults are production): `CODETEAM_QUEUE_DIR` (land and zone-tool read a leading `~` as HOME), `CODETEAM_QUEUE_CONF`, `CODETEAM_BUILD_BUDGET`
(budget when `queue.toml` has none); `CODETEAM_BUILDQ_TICK` (seconds between decisions and polls, 1.0);
`CODETEAM_BUILDQ_IDLE_EXIT` (seconds of an empty queue before the runner exits, 0 = never);
`CODETEAM_BUILDQ_LOAD_FILE` (a file whose second whitespace-separated word is the swap fraction, read instead of the machine; the first word is ignored; a missing second word gives 0.0, and an unreadable file or invalid fraction falls back to the machine);
`CODETEAM_BUILDQ_START_WAIT` (seconds a client waits for a runner it started, 10; `zone-tool job submit --wait` and `job wait --max` stop at their limit if sooner; also the slot client's maximum wait for a running inherited job's null pid, measured from the start of that wait; on expiry the ticket fails verification and the client takes a new one, leaving the old job for the runner); `CODETEAM_BUILDQ_STALE` (60);
`CODETEAM_BUILDQ_LOCK_WAIT` (seconds a take of `Q/.lock` through buildq's interface waits before giving up, including runner, slot client and zone-tool writes; 1800 by default; 0 or less gives up at once; a value above `threading.TIMEOUT_MAX` is clamped to it; an unset, blank, unreadable or non-finite value gives 1800. A stalled queueing write leaves no job written; a stalled own-turn claim leaves the job queued; a stalled fingerprint stamp leaves the build running unstamped. Each writes a lock-wait fault line; see `build-queue.md` for the client outcomes);
`CODETEAM_BUILDQ_GONE_GRACE` (seconds zone-tool's `job wait` and `job submit --wait` watch a running job's gone process before answering it, 10; the answer is at once, not after this, when the runner is hung and the job is not a fallback);
`CODETEAM_BUILDQ_LAUNCH` (launchctl substitute for any queue; zone-tool reads a leading `~` as HOME; with no installed job serving the queue, it is run with `kickstart` and no target); `CODETEAM_BUILDQ` (runner used only by the test fake,
default `<repo>/bin/codeteam-buildq`); `CODETEAM_JOBS_PER_SLOT` (threads per gated job, 4: it sets `CARGO_BUILD_JOBS` and `RUST_TEST_THREADS` for a gated cargo call, each only when the caller has not set it; Orc-Dan #45763, ADR 0201);
`CODETEAM_SLOT_CLASS` (when not empty, the class of a `bin/codeteam-slot` job, over `slot_class`'s own choice; below);
`CODETEAM_SLOT_NO_FALLBACK` (unset; `1` makes a gated `codeteam-slot` call take no fallback, so a queue fault exits 7 with its one `ccdan slot: ` line and nothing runs. zone-tool sets it on the cross check; see zone-check. It only takes a way out of the queue away, so it grants nothing; ADR 0231);
`CODETEAM_XCODEBUILD_SILENCE` (seconds of silence and low CPU before the watch ends a gated xcodebuild, 1200; a value that is not a number, not finite or not above 0 gives the default);
`CODETEAM_SCCACHE_BIN` (the sccache binary `bin/sccache-wt/sccache` runs, else `/opt/homebrew/bin/sccache`; a leading `~/` is expanded against HOME; for a call that reaches sccache the wrapper also sets its own fixed `TMPDIR`, `~/Library/Caches/codeteam-sccache-tmp`, so the shared sccache server never keeps a session's scratch `TMPDIR`); `ZONE_CHECK_GROUP_BLIND` (unset; `1` in a team's manifest env declares that its `ZONE_CHECK_CMD` does not read `GROUP`; honoured only when `ZONE_CHECK_CMD` is set and no `TARGET` is given; see zone-check).

**`bin/codeteam-slot`.** A gated command writes a slot job, makes sure a runner runs, waits until the job is
`running`, sets `CODETEAM_SLOT_HELD=1` and execs `bin/buildq/slot/run_tool.py`, which runs the tool as its child (a gated xcodebuild under the silence watch), records its exit in the job file and ends the way the tool did, except on a requeue-wait fault, where it exits 75 (temporary: the result is not available; resubmit once, as for an unknown exit; the same 75 a queued-twin waiter gives when the runner and the twin are both gone and nothing recorded the twin's exit; Orc-Dan #37458 (6) and #38688; ADR 0170). A call with no job file execs the tool directly (a gated xcodebuild into `xcodebuild_watch.py`, as on the held path); only an ungated xcodebuild execs xcodebuild directly. A command that is not gated, or that has `CODETEAM_SLOT_HELD` or
`CODETEAM_BUILDQ_TICKET` (inside a job), runs at once and writes nothing. A call that only asks for information runs at once, ungated: xcodebuild with one of its info flags
(`XCODEBUILD_INFO` in `bin/codeteam-slot`), and cargo with one of `--version`, `-V` or `--help` (`CARGO_INFO` in
`bin/codeteam-slot`) before any `--`, whatever the subcommand (`cargo clippy --version` runs ungated), and a `ccjin prove` every one of whose `--level` values the tree's Jin does not declare, since Jin refuses it without running a test (buildq a3cb41090 and 7b3134455; Orc-Dan #38695 and #38761; ADR 0170; fix-forward: buildq learns this from Jin's `prove --plan`, not by reading `jin.toml`); flags after `--`
belong to the built program, so `cargo run -- --version` still builds. While its job is queued it says once that the
worktree is still being warmed when `hold` is `"warm"`. Any fault on the queue path, no runner, or a stale beat while the
job is still queued runs the build at once and says so on stderr, except when no fallback is requested. With `CODETEAM_SLOT_NO_FALLBACK=1`, a queue fault after the call creates its own job attempts to withdraw that job even if the first read of it fails; a joined twin is not withdrawn on its read fault. If withdrawal fails, the refusal names the job and says it is left for the runner to settle. It writes no slot lock files and reads neither `CODETEAM_COMPILE_SLOTS` nor `CODETEAM_SLOT_DIR`. The job's class (`slot_class`) is
`CODETEAM_SLOT_CLASS` when that is set and not empty; else, with `CODETEAM_LANDING=1`, `full` when `CODETEAM_TEST_GROUP` is `validation` and `land` otherwise; else `dev`.
A cargo call (gated or not) whose git top level is a request folder, `<root>/wo/<zone>/<order>` under a `team-*` root (`request_folder` in `bin/codeteam-slot`), runs with `CARGO_INCREMENTAL=0` whatever the manifest says; in any other folder (a zone folder, a landing tree) the caller's value stands.
`python3 -m buildq.watchdog.clear_incremental` (run from a checkout's `bin/`) is the one-time clear of the `incremental` folders under `cargo-target` in each Rust team's `jj-integration` and request trees (a Rust team is one whose manifest sets `CODETEAM_CARGO_TARGET=1`); it is not part of the watchdog's pass. Its output lines are `freed BYTES FOLDER` for each folder removed; `skipped TREE: a build is queued or running` for a tree with a build queued or running, which is left whole; `skipped ROOT: no build queue at Q` for a team whose last queue folder is missing; and last `freed TOTAL bytes in total`.

### The warm lock's holder record (settled S-15)

`share/claude-hooks/worktree-create.py` writes one JSON object on one line, ending in a newline, over the contents of
`<git dir>/codeteam-warm.lock` (truncate, then write) through the held lock fd once the detached warm has started:
`{"pid": int, "team": str|null, "session": str|null, "worktree": str|null, "tool": "warm", "since": int}`. `pid` is the
detached warm's (the `python -c` wrapper that runs `make warm`), `since` is epoch seconds, `team` is the first `team-<x>`
folder in the worktree's path, `session` is `CODETEAM_SESSION` (an empty value counts as null).

Best effort: any error building or writing the record is swallowed, and the warm goes on as it would without it. Nothing
clears the record, so it outlives its holder; a reader counts it only while its `pid` is alive. The write is not atomic,
so a reader can see an empty file or the previous holder's record for a moment; an empty, old-format or unreadable file
means unknown. The flock is the only truth: the runner probes it (try, release at once) to keep a job queued while its
worktree is still being warmed, and readers never take, test or release it for any other reason.

`CODETEAM_EXCHANGE` is the exchange worktree `zone-tool warm` also clones from; a leading `~` is read as HOME. Dan's lane launch does not export `CODETEAM_EXCHANGE` for a lab team.

Tests: `tests/zone/unit/test_zone_tool_buildq_launch.py` (zone-tool's kickstart and its label from the installed plists, the no-job reason, override and errors), `tests/zone/unit/test_zone_tool_start_runner.py` (a leading `~` in the override expands to HOME), `bin/buildq/runner/tests/test_slot_start_runner.py` (the same for `codeteam-slot`), `bin/buildq/runner/tests/test_buildq_team_slot.py`
(the team guarantee, the quick lane and the heartbeat's `teams`), `tests/zone/unit/test_zone_tool_job_line.py` (the status line's `guarantee`),
`tests/unit/test_codeteam_job_team.py`, `test_codeteam_team_slot.py`, `test_codeteam_team_counts.py`, `test_codeteam_startable.py`, `test_codeteam_class_pick.py`, `test_codeteam_pool_admits.py` (the share modules), `zone/tests/buildq-sched.sh`, `buildq-restart.sh`, `bin/buildq/runner/tests/test_buildq_install.py`, `buildq-e2e.sh` (the runner),
`tests/zone/unit/test_queue_commands.py`, `tests/zone/integration/test_queue_fallback.py`, `tests/zone/integration/test_fallback_cancel_stops_run.py`, `tests/zone/validation/test_make_job.py` (the verbs and make targets), `slot-queue.sh`, `slot-record.sh` (codeteam-slot),
`warm-lock-record.sh` (the warm lock record).

### share/claude-hooks/codex-hook.py: Python child imports

For a valid seated Codex hook dispatch, the entry runs a Python hook in an isolated Python child (`-I`) through the entry script, which adds the installed Dan `lib` to its import path. The child receives the hook's arguments and stdin; its stdout is converted to the Codex answer and its exit is passed back. An `ImportError` that reaches the dispatcher, including one re-raised by a dispatched child, prints `codex-hook: refused, import failed: ...` on stderr and exits 2 instead of silently skipping the hook. This does not change exceptions swallowed inside a hook.

With no session the entry exits 0 without running the hook. A missing or invalid hook name also exits 0; it attempts to log the bad name, but a logging failure is ignored. If importing the environment-name helper fails, the entry uses `CODETEAM_SESSION` to distinguish a valid seated dispatch from the silent no-seat and invalid-name cases.

Tests: `tests/runtime/integration/test_zone_guard_codex_hooks.py` exercises dispatch without `PYTHONPATH` and import failures in a copied installation.

### share/claude-hooks/agent-effort-guard.py: the bake-off exception (settled S-8, amended by R-30)

The hook handles Claude Code `Agent` and `Task` and Codex `spawn_agent` and `collaborationspawn_agent` calls. Before a `request-lead` start, it asks the shared dirty-folders check for `<team root>/land/wo`, using Land's publication reader above. It denies the start for unreadable-record rows and for published or retired-before-join residue owned by the starting zone, naming the reason and clean command. Other rows are reported on stderr without blocking: joined or push-pending work and failed landings are left in place, with the failure step and reason shown when available; another zone's published residue names its owner and clean command. The hook attempts a NOTE to orc for each failed landing, naming its folder and failure; for published or retired-before-join residue with a recorded zone it attempts a NOTE to that zone naming the folder and clean command. Notices are deduplicated by folder and state, so rows for a folder and its build output do not repeat the same state notice. A failed notice is reported on stderr. It logs each unreadable record once to the shared fault log and sends a NOTE to its zone or orc. If the check cannot run, it allows the start and reports the failure on stderr and in a dirty-folders-check fault line.

Before applying the bake-off exception or dropping a model, the guard resolves the call's model through `dan.model.harness.resolve` (SPEC v5.5 §31 step 4). It supplies the calling harness alone as available and an empty narrow; on Claude Code, `CLAUDE_CODE_SUBAGENT_MODEL` overrides the named model. A broken routing rule refuses the call with exit 2 and its text on stderr, and writes one `tool hooks` line to `~/.local/state/code-chi/tool-faults.log` naming the rule, agent, model and harness. If the fault line cannot be written, it prints one more stderr line saying so and still exits 2. It writes no hook-events or own log entry and sends no NOTE for that refusal. A model excluded by the default narrow is refused as `manifest-narrow`. Allowed calls continue as before.

For an allowed call it drops `model` and `effort` from subagent starts through
`updatedInput` and logs each drop. The loop's restart mark `restart_pending` never refuses a call
here: the seat goes on starting leads while it is marked (SPEC v5.5 §9 step 9). The one
exception to the drop is a `subagent_type` of exactly
`bakeoff-worker` (`BAKEOFF_AGENT` in `dan.hooks.agent_effort_guard.bakeoff_agent`): its `model` passes through
unchecked, and its `effort` is kept when it is exactly `medium`, `high` or `xhigh` (case-sensitive; `BAKEOFF_EFFORTS`
and `bakeoff_effort` in `dan.hooks.agent_effort_guard.bakeoff`). Any other effort is dropped through `updatedInput`, so the agent file's effort
applies; a bakeoff-worker start that passes the routing and lead-start checks is not refused for its effort, and with nothing dropped its input passes
unchanged (no hook output). Every bakeoff-worker start that is not refused writes one JSON row
`{t, session, agent, description, model, action: "kept", effort, effort_action}`, where `model` is the value given or
`"no model given"`, `effort` is the value given (kept or dropped) or `"no effort given"` (absent or `""`), and
`effort_action` is `"kept"`, `"dropped"` or `"none"`. A prefixed or look-alike name (such as `x:bakeoff-worker`) gets
the normal drop of both.

After the lead-start and routing checks, if importing the bake-off module raises an exception for an exact `bakeoff-worker` start, the guard refuses with exit 2 and an import diagnostic rather than starting it as an ordinary agent. It attempts one shared `tool hooks` fault line with reason `bakeoff-import`; repeated faults follow the existing notification policy. Ordinary starts do not import the bake-off module and keep their existing handling. The missing-module dispatch case is covered by `tests/runtime/integration/test_zone_guard_codex_hooks.py`.

The log is `<CODETEAM_HOME>/scratchpad/usage/agent-effort-guard.log`; with `CODETEAM_HOME` unset it is
`scratchpad/usage/agent-effort-guard.log` under the hook's own repo (`Path(__file__).resolve().parents[2]`). Missing
folders are created and write errors are ignored. On the installed Claude Code (2.1.321) the Agent tool's `model`
field accepts only `sonnet`, `opus`, `haiku` and `fable`. On the same install (hand-checked 2026-11-12) its `effort`
field takes `low`, `medium`, `high`, `xhigh` and `max`, and `medium`, `high` and `xhigh` each reached the hook as given.

Tests: integration `zone/tests/integration/test_agent_effort_guard_hook.py` (54 parametrized cases and four standalone tests, 58 items total) and `zone/tests/integration/test_agent_effort_guard_lead_start_gate.py` (36 cases), which run the hook as a subprocess;
the restart refusal: `tests/runtime/test_zone_restart_refuse.py` (9 cases that run the hook's `main` in process).

### Shell-loop guard: parser import failure

`dan.hooks.shell_loop_guard.main.decide` converts exceptions while importing `dan.hooks.shell_loop_guard.loops` to an `ImportError` naming the module, exception type and error. For a valid seated Codex Bash dispatch, this exits 2 with an import diagnostic and no allow output, and attempts to append one shared fault-log line. A failure to report the fault does not suppress the refusal. An `ImportError` from calling the parser still propagates; other exceptions from the parser call produce no decision. The ordinary non-Codex hook entry retains its existing fail-open handling. `tests/runtime/integration/test_zone_guard_codex_hooks.py` covers missing, invalid and initialization-failing `loops` modules through the dispatcher.

### share/claude-hooks/zone-guard.py: the hotfix notice file

Hotfix notice file. The zone guard reads a hotfix notice for a request at `<team root>/land/wo/<request>.hotfix-notice`,
beside the request's record `<request>.json` (as with `<request>.bounce.txt`); land's code does not write it yet. Plain
UTF-8, shown verbatim and whole. The zone guard's PostToolUse hook shows it once to that request's lead (agent type
`request-lead`) at the lead's next tool call whose cwd or paths lie in the request folder `<team root>/wo/<lane>/<request>`.
The request name is that folder's name. Before reading, the hook renames the file to
`<request>.hotfix-notice.shown`; if the rename fails, nothing is shown. A later notice is a new
`<request>.hotfix-notice` and is shown in turn. Without the team root or lane in the hook's environment, nothing is shown.

### bin/codeteam-land: the review after each publish (v5.5; R-36, S-29)

Nagatha reviews each published squash (SPEC v5.5 §9 step 6, R-36). The squash's change ID stands where v5.4 has the
feature: in the ask, in filing and listing findings, in marking the review done and in the layer check (S-29 item 1).
There is no feature record, no round and no feature wait. `<m>` is the manifest; `<change>` is a published squash's
full change ID or a unique prefix
of one (two different published change IDs matching a prefix: refused as ambiguous). Two records in the tool's
`land/` folder hold its state: `v55-fixes.json` and `v55-reviewed.jsonl`.

- **The ask.** After the publish is recorded, `bin/land_v55/publish_landing.py` sends one REQUEST to each name in
  `owners(team)` (Nagatha when she is on the team), when `[review_after]` is enabled. It names the change ID, its
  zone, the base and the published commit, gives the commands below (with `git -C <repo> diff <commit>^ <commit>`),
  and says nothing waits for it. A failure to send it is one stderr line, `ask for review of <id> not sent: <error>`,
  and a `{"time", "change_id", "result": "review ask not sent", "error"}` row in the team log (a failure to write
  that row is dropped); it never fails or delays the publish or the zone moves (S-29 item 4).
- **`codeteam-land <m> finding <change> --zone <z> --where <w> --severity 1|2|3 --kind <kind> --what <text>
  [--belongs <where>] [--receipt <id>|none]`** files a finding (`CODETEAM_SESSION` required). A missing field, a zone that is neither one
  of the team's zones nor `orc`, `--wo`, or a `<change>` that is not a published change is refused. The finding's id
  is `<full change ID>#n`, n counting that change's findings from 1. Its record holds `id`, `time`, `by`, `also`,
  `feature` and `change_id` (both the change ID), `commit` (the published commit), `wos` (empty), `zone`, `where`,
  `severity`, `kind`, `what`, `belongs`, `state` (`open`), `fixed_by`, `closed` and `reason` (null); on a ccjin team it also holds `receipt` (the `--receipt` value: a receipt id, `none`, or null when not given), and a `Reason: code-wrong` finding without `--receipt` is refused (exit 5). Except as said below, it is routed as
  one FIX-FORWARD REQUEST to the zone's coordinator, the orchestrator for `orc` (S-29 item 2, S-9), naming the id,
  zone, change and commit, severity and kind, where and what, and the two ways out: `codeteam-land <m> squash <z>
  --fixes <id>` and `codeteam-land <m> finding-drop <id> --reason <why>`. It prints the id. A finding with `--kind
  security` has the same record; its message goes through `security_fix_forward` (below) with about `change <change
  ID> at <first 12 of commit>` and fix `codeteam-land <m> squash <z> --fixes <id>`, so the orchestrator also gets the
  SECURITY NOTE when the zone's coordinator is not the orchestrator (the routing lives in `bin/land_v55/route_finding.py`, called by `bin/land_v55/change_finding.py`). A severity 3
  finding of any other kind than `security` or `comment`, whose `--where` path (before the first `:`) is not a `.md` under
  `docs/design/` or `rules/` (`spec_doc`), goes to `daily_fix_forward` instead: it joins `fix-forward/<zone>-<day>.json` in the
  team's folder (`fix_batch`: `{"zone", "day", "fixes": [ids]}`, written under the findings lock). It sends one REQUEST to the
  coordinator, naming the record and saying the ids go up in one squash with `--fixes` for each, only when it starts the record
  (no record, or none of its ids still open: the record is reset to that id); a later one sends no message and prints
  `<id>: joins the fix-forward in <record>` on stderr. A `comment` finding (any severity) not on such a `.md` instead joins
  `fix-forward/docs-<zone>.json` (`bin/land_v55/docs_fix_forward.py`, the same `fix_batch` rule), here and in the v5.4 backlog
  review (`bin/land_v55/core/review/cmd_finding.py`, `_route_backlog_finding`). The one that starts it sends one REQUEST to
  the guard, saying what he does with that docs-only work order. Here he cuts a request folder for it (`codeteam-land <m>
  wo-cut <z> <wo>`), fixes its findings there with comment-integrity, commits them and runs `codeteam-land <m> join <wo>`;
  the zone coordinator's next squash carries it up (`codeteam-land <m> squash <z> --fixes <id>`, one `--fixes` for each id
  in the record). When the guard files that first finding himself,
  no REQUEST is sent and the same text goes to stderr. A later one sends no message and prints
  `<id>: joins the docs-only work order in <record>` on stderr.
  A finding on such a `.md` stays its own FIX-FORWARD REQUEST, never batched, and so does every other sev 1-2 finding
  here that is not a comment. A backlog sev 3 code finding joins the day's record as above.

  **Delivered advisory routing** (land `mvwknvrmtsnltnwwtxppyuxykyyzrupx`; SPEC v5.5 §9 step 7 interim). Land records
  integration findings as before but sends an advisory NOTE to the designer, or to the orchestrator if the team has no
  designer, rather than automatically sending a work REQUEST or assigning a fix-forward order. The existing severity 3
  daily and comment docs-only records still group findings: the finding opening a group sends one NOTE naming its record;
  later findings join without another NOTE. Other findings each send a NOTE. Security findings remain recorded and also
  send the orchestrator a SECURITY NOTE under rule 12; they hold no work. Designer notes begin `FIX-FORWARD <id> |` so
  the existing message log and finding-drop withdrawal can identify them. An individual note names the squash command
  for use if authorized and the finding-drop command; a group note names the group record. These are the delivered
  routes in place of the automatic REQUEST routes described above.
- **`codeteam-land <m> finding <change> --same-as <id>`** adds the caller to the `also` of finding `<id>` on that change (unless
  the caller filed it) and sends no request, as v5.4's `--same-as` does; an `<id>` that is not one of that change's
  findings is refused. It prints `<id>: <name> agrees (no new request)`.
- **`codeteam-land <m> finding-drop <id> --reason <why>`** marks the finding `dropped` (`state`, `reason`, `closed`,
  `dropped_by`: `CODETEAM_SESSION`, else `?`), prints `<id>: dropped`, and withdraws that finding's FIX-FORWARD messages
  whose turn v2 has not run (queued, held, or delivered with the turn not yet seen) (`bin/land_v55/core/review/cmd_finding_drop.py`). `Team.notify` (`bin/land_v55/core/shared/team.py`)
  appends the output of its notify command (`codeteam2 say` prints the message ids) to `fix-forward-sent.log` in the
  tool's `land/` folder for any message whose text starts with `FIX-FORWARD ` (the finding, daily, docs, security, recheck and
  validation requests). `finding-drop` takes the ids logged on lines holding `FIX-FORWARD <id> |` and runs one `codeteam2 drop
  <m> <ids> --note "finding <id> dropped"` (the command is `[land].withdraw` when set); v2 leaves a message already delivered and
  past its turn. With no log or no ids nothing runs. A `slow#N` follow-up is dropped in `slow-tests.json` and withdraws nothing.
  Three limits: posts made before `notify` logged them are not withdrawn; a drop within seconds of a post can miss its id, since
  the `say` runs in the background; the log is never trimmed.
- **`codeteam-land <m> finding-rekind <id> --kind K [--severity N] [--zone Z]`** changes an open finding's kind (and severity and zone when given) in its findings file, appends `{from, to, by, time}` to the row's `rekinds`, removes `<id>` from `fixes` in every `fix-forward/*.json` record and routes the row again with `route_finding`. It prints `<id>: <old> -> <new>`. It refuses off `[land]` v55, on an id that is not open, on an unknown zone, and on a finding not filed on a published change (`<id> was not filed on a published change; finding-rekind takes a finding on a published change`), saving nothing (`bin/land_v55/rekind_finding.py`).
- **A recheck whose failing steps all could not run** files one finding, not one per step (`apply_recheck_findings`,
  `bin/land_v55/core/recheck/apply_recheck_findings.py`). When every non-passing step's tail holds the same `the check could
  not run: <why>` line, they count as one failing test, `compile batch (<cause>)`, opened against the first failing step's owner
  with zone `orc`, so one FIX-FORWARD REQUEST goes to the orchestrator. It says `Its check did not complete (<cause>), so this is
  no verdict on the code`, gives the `finding-drop` way out and asks for no work order. The finding stays open while any step of
  a later recheck still refuses with that cause, and closes (reason `no longer refused at M <first 10 of M>`) on a recheck where none
  does. In a recheck where other steps fail for other reasons, a step with that refusal keeps its own zone's finding, with the
  same no-work-order text (`open_recheck_finding.py`).
- **A failing compile step in a recheck, outside a move recheck,** is opened against `fix_forward_owner`'s zone for the
  folder in its `compile <zone> (<folder>)` name (`orc` when no zone holds it or two tie) or against `orc` for the compile
  batch step (`compile batch (<cause>)`), not the landed zone
  (`bin/land_v55/core/recheck/compile_step_owner.py`); the owner row still sets the finding's feature and work orders. A step
  whose landed record is None, and any other step, keeps the usual owner.
- **A skipped step never becomes a finding.** A recheck test whose result is `skipped` (step outcome `SKIPPED`: the step's command exited 8, zone-tool's
  no check to run) is passed over by `recheck_findings`: it opens, grows and closes no finding, and the compile-batch rule above does not count it as failing
  (`step_failed` is true for any outcome but `PASS` and `SKIPPED`).
- **The recheck finding's REQUEST** (`open_recheck_finding`) asks, on v5.5, for the fix in the zone's next squash
  (`codeteam-land <m> squash <zone> --fixes <finding id>`).
- **The batch fix finding's REQUEST** (`batch_fix_finding`, `share/codeteam_batch_fix_finding.py`) asks, on v5.5, for the
  fix in the zone's next squash (`codeteam-land <m> squash <zone> --fixes <fid>`). A step that refused (`the check
  could not run: <why>`), or the compile batch
  step, instead gets `Its check did not complete (<cause>), so this is no verdict on the code` with the `finding-drop` way out.
- **Security findings (rule 12, Bob 2026-11-17).** A security finding never holds work: it is recorded with
  severity, location and owner, raised to the orchestrator, and fixed forward by an order in the owning zone.
  Findings of other kinds hold.
  - **`bin/land_v55/security_fix_forward.py` `security_fix_forward(team, finding, about, fix)`** sends one REQUEST
    to the owning zone's coordinator (the orchestrator for `orc`): `FIX-FORWARD <id> | zone <z> | <about> | sev <s>
    security | <where>: <what> | from <by>. A security finding holds nothing (rule 12): open a fix-forward work
    order; it goes up with <fix>. Not real: codeteam-land <m> finding-drop <id> --reason <why>.` When that
    coordinator is not the orchestrator, it also sends the orchestrator one NOTE: `SECURITY <id> | zone <z> |
    <about> | sev <s> | <where>: <what> | from <by>. Recorded open and sent to <coord> as a fix-forward; it holds no
    work.`
  - **`send-back` is not for a security finding.** Kong files one after publish with `codeteam-land <m> finding
    <change> --kind security`, where it holds nothing. `send-back`'s findings carry no kind and hold the change
    until Kong approves again. `send-back` takes no landing lock: under the approvals lock (`approvals_lock`) it refuses (exit 5, nothing recorded) a change whose commit is already on the base branch (`commit_on_base`), else writes the round, then drops the approval. It waits at most for G8's approvals window, from G8's second review read until base has moved, so a send-back before that read takes the change out of its batch. `approve`, `land-change`, `land-verdict` and `publish` do not stop on an open finding, so
    none holds on a security finding.
  - **`codeteam-land <m> sent-back-drop <change> --reason <why>`** ([land] v55) marks the latest round of
    `land/sent-back/<change>.json` dropped, for a send-back filed in error: it sets the record's `dropped` to `{by, reason,
    time}` (`by` is `$CODETEAM_SESSION`, `?` when unset; `time` is now) and writes the record back whole, its earlier rounds
    and every other field unchanged, and prints `sent-back <change>: latest round dropped`. `<change>` is the file's name as
    given, so it is the full change ID; it is not resolved from a prefix. It runs under the landing lock and, inside it, the
    approvals lock, the lock `send-back` writes its round under. `findings --open` stops listing the round; `findings-count`, `show --since-approval` (which still reads its
    commit) and G8's recheck still see it, and the recheck still holds a landing member at that commit until Kong approves
    again, since the approval `send-back` removed is not restored. Refused (exit 5, nothing written; messages on stderr):
    `sent-back-drop needs [land] v55` on a team without [land] v55; `sent-back-drop <change>: no sent-back record at
    <path>` when the file is missing or is not a sent-back record; `sent-back-drop <change>: its latest round is already
    dropped`. `--reason` is required and may not be empty or blank: the argument parser refuses it with exit 2. A later `send-back` of the change keeps the
    dropped round, still marked dropped, under `earlier`; its new round is open (`bin/land_v55/cmd_sent_back_drop.py`,
    `cmd_send_back.py`, `sent_back_open.py`).
  - **No public step.** No step in `codeteam-land` or `bin/land_v55` makes code public: the publish of G8 moves the
    team's private base. The public gate is `publish_refusals(ports, team, main, candidate)`
    (lib/dan/landing/publication/publish_refusals.py), which `codeteam publish` calls before main moves. It refuses
    while any security finding, of any severity, is open on a change in main..candidate, or any other severity-1
    finding, or any open validation failure. It names each finding, and it refuses when a change's work orders
    cannot be read.
- **Tool findings (tatertot 2.3 and 2.5; S-55).** This entry applies on v5.4 and v5.5 alike.
  - **`bin/land_v55/record_tool_findings.py` `record_tool_findings(team, report, wo, rules) -> list[str]`**, bound into
    `bin/codeteam-land` by `bin/land_v55/__init__.py` `FILES`, records the errors in one Tao report as
    findings on work order `<wo>`. `report` is the JSON of `cctao check --json` (its stdout;
    `report_at_top` makes the paths relative to the top when the rule file is in a subfolder (for `cctao` only);
    Tao's contract:
    team-temperare Orc-Temperare `ledger/reports/stage2-handoff-2026-11-17.md`). The caller, the check command `tool-check` (the
    next entry), hands it the report of every `cctao` run that exits 1, 4 or 6; exit 1's report also holds any
    security errors. `rules` is the rule file `cctao` ran with, a path relative to the repository top. The caller hands
    each finding's `path` relative to the top (`tool-check`'s `report_at_top` for `cctao`; `check_command`'s paths are used
    as given); the recorder uses it as given.
  - Only a finding with severity exactly `error` is recorded; warnings and every other severity are not.
  - **`bin/land_v55/append_findings.py` `append_findings(team, f, build) -> list[dict]`**, bound into
    `codeteam-land`: under the findings lock (`FindingsLock`) it loads `land/findings/<f>.json` (`load_findings`),
    calls `build` once with a copy of the loaded rows, and when `build` returns rows saves the loaded rows followed by
    them, in order (`save_findings`), and returns them. `build` runs under the lock, so ids numbered from the rows it
    is handed (`<f>#<n>`) are unique. A raise from loading or from `build` propagates with nothing saved; no rows, no
    write. `record_tool_findings` and `change_finding` file their rows through it. A caller outside `codeteam-land`
    can reach it by loading `bin/codeteam-land` as a module and calling
    `append_findings(Team(<manifest>, create=False), <wo>, build)`.
  - **Findings storage port.** `dan.landing.review.findings_store.FindingsPort` exposes `file(team, key, build)`,
    `get(team, key=None, *, open_only=False, zone=None)` and `tally(findings, sent_back, receipts=False, *, g2=())`.
    `LocalLanding.findings_store` lazily selects and caches `LocalFindings`, which delegates filing to the locked append
    above, filters reads by open state and zone, and delegates tallies to the existing counts implementation. A keyed
    read returns an empty list for a missing record and raises for malformed JSON; an aggregate read skips malformed
    JSON records. The in-memory `LandingFindingsStandin` implements the same operations, with filtering and counting
    supplied to it. `zone/tests/integration/test_landing_findings_store_contract.py` exercises both implementations.
    This adds the port and local selection; existing production findings callers have not yet been migrated to it.
  - **The store.** The reviewers' findings file `land/findings/<wo>.json`, written under the findings lock only when a
    row is new. The id is
    `<wo>#n`, counting on from the rows already there. A record holds `id`, `time`, `by` (`cctao`), `also` (`[]`),
    `feature` (the work order), `wos` (`[<wo>]`), `zone`, `where` (`<path>:<line>`, or the path alone when the
    finding's `line` is null, as for dependency findings), `line` (the finding's int, or null; null on rule-file
    rows), `severity` (2), `kind` (`cctao`'s
    kind), `what` (`Reason: <rule id> <cctao's what>`), `belongs` (null), `fixed_by` (null), `state`, `closed` and
    `reason`. `zone` is the path's fix-forward owner (`bin/land_v55/fix_forward_owner.py`: the one zone whose longest owned
    entry holds it, `.` counting least, so a path only one zone's `.` holds stays that zone's; `orc` when none does; `orc` on a tie).
  - **Severity 2.** On the 1|2|3 scale a 1 is a reviewer's "exploitable now, or secrets exposed" (perkins-land), which
    a rule hit cannot judge.
  - **Dedupe.** A finding is not recorded again when that file already holds a row by `cctao` with the same `what`
    and the same path, from an earlier call or earlier in the same report. A row's path is its `where` itself when
    its `line` is null, and its `where` without `:<line>` when `line` is an int; a row with no `line` key (written
    before the field existed, by a recorder that refused a null line, so its `where` is `<path>:<int>`) has its
    `where` without one trailing `:<digits>`, or the whole `where` when there is none. Such a row cannot show whether
    a path ending in `:<digits>` had a line; it is read as lined. A row that has the key never has a digit suffix of
    its path read, so path `a:3` with a null line and path `a` on line 3 are two rows. The same rule, path and
    message on the same work order count once; the line does not count. A deduped finding sends nothing again.
  - **Kind `security`.** `state` `open`, `closed` and `reason` null. After the lock is released it is raised through
    `security_fix_forward` with about `work orders <wo>` and fix `codeteam-land <m> squash <zone> --fixes <id>`:
    one FIX-FORWARD REQUEST to the zone's coordinator,
    and a SECURITY NOTE to the orchestrator when that coordinator is not the orchestrator. It holds nothing (rule 12).
  - **Any other kind (such as quality).** `state` `refused`, `closed` its time, `reason` `refused by the check slot; sent back
    to the lead`. No message: the slot's refusal already sent the work back, and no reader that acts on open findings
    acts on it.
  - **Rules that cover nothing (`cctao`'s 6).** Each entry of the report's `covers_nothing` (a repository rule whose paths
    match no file) is recorded after the error findings, in list order, as an open row against the rule file `rules`: kind
    `rule-file`, `where` `rules`, `line` null, `what` `Reason: <rule> covers nothing`, severity 2, `wos` `[]`, `feature`
    the work order, `state` `open`, `closed` and `reason` null, `zone` the fix-forward owner of `rules` (as above;
    `orc` when none). It is a fix-forward on the rule file: with no `wos` it holds no work order and does not count against
    first-time; no message is sent; it is deduped as any row; a fix lands with `--fixes <id>`. An absent or null
    `covers_nothing` lists none. The shape is confirmed by Tao: entries `{rule, engine}`, the key always
    present, `[]` for none; `tool-check` reads only `rule`, and a report in another shape fails closed (the check could
    not run).
  - It returns the ids it recorded: the error findings' in report order, then the `covers_nothing` rows'.
  - **Errors.** `ValueError`, with nothing written and nothing sent, when the report is not JSON, is not an object, its
    `findings` is not a list, a finding is not an object, or an error finding lacks a str `rule`, `kind`, `path` or
    `what`, or its `line` (the key must be present) is neither an int (a bool is not one) nor null; also when
    `covers_nothing` is neither absent nor null (no rules) nor a list of objects each with a str `rule`.
  - **Readers.** `findings-count` counts these rows with the reviewers' (by their kind, `security` or any other, raiser
    `cctao`, Reason the rule id); `findings` lists them; first-time (`cmd_first_time`) counts a refused or open
    tool row on a work order, within its days, like any finding not dropped, so that work order is not first-time right.
    First-time and the Stage 3 hold read `wos`, so a `rule-file` row (`wos` `[]`) counts for neither.
- **Partner pin reuse.** When checking a forward partner move, land can retain the member's recorded partner evidence if the old pin is an ancestor of the current side, or for a rewrite when the patches match or the move leaves the member's own paths and their reach unchanged in both directions. An unreadable comparison refuses reuse.
- **Set pin refusals.** `tool-check --set` refuses with exit 2 before moving anything when set members have stale pins. A member is stale when a named partner's recorded pin is no longer an ancestor of its current pin, the member's HEAD does not contain the current pin, and the partner's tree changed. A partner that only gains commits or whose rewrite leaves the same tree does not trigger the rewrite test. Staleness propagates to members that name a stale member, including through cycles. The refusal names stale members upstream first, their request folders and join commands, then the set check command. `join` refuses with exit 3 when a stale member is upstream of its target outside the target's own cycle; the target's own staleness and its cycle partners' staleness do not by themselves refuse its join.
  `tool-check --set` holds the set lock `v55-set-NAME.lock` from the pin read through row appends. The lock order is the set lock, member zones' ZIT locks, then `checks/.lock`; no caller takes the set lock while holding a ZIT lock. An unjoined member with a request folder is pinned at that folder's HEAD. For a joined or folderless member, the check collects recorded partner tips held by the folders naming that member; when those usable tips resolve to one distinct commit it pins that commit, otherwise it uses the partner side. A folder that does not hold a usable recorded tip is skipped when collecting those tips. A folderless member has no commits of its own and is never stale. A join is also refused when a member's pin cannot be read, but not merely because a member has no folder. `tool-check --set` refuses an unjoined member without a request folder because it has no tree to check; cut the folder first.
- **Check command (tatertot 2.1; S-54).**
  - **`codeteam-land <m> tool-check [--wo <key>] [<path>...]`** (`bin/land_v55/cmd_tool_check.py`, with
    `cctao_check_run.py`, `check_command_run.py`, `tool_check_key.py`, `tool_check_base.py`, `report_at_top.py`, `json_or_none.py`, `missing_root_files.py` and `print_tool_findings.py`) is the check a
    team's `ZONE_CHECK_CMD` calls after
    `make --no-print-directory check`, for example `make --no-print-directory check && codeteam-land <m> tool-check`;
    zone-tool hands it the slot's paths. It finds the git top level of the current folder
    (`git rev-parse --show-toplevel`).
    - **A sparse request folder is checked in a full tree** (Bob, 2026-12-23, via creator #47018; land's
      tool-check-full-tree, Coord-land 20:37; ADR 0212). Some checks need a complete workspace: a root `Cargo.toml`
      workspace whose members the sparse folder lacks, as in ccvcslib's apple-silicon-docs request on the Mini. In a
      sparse request folder, the check runs in a temporary full detached checkout of the request's exact HEAD.
      - **Only the commit.** HEAD must be clean (unsaved work is refused as before, §32). The checkout holds
        HEAD's committed tree and nothing else: no uncommitted file, no untracked file and no other folder's state.
        It sits apart from every folder a seat works in.
      - **The record keeps the request.** It is keyed and recorded as the request folder's own: the `--wo` key,
        the request folder, the `checked_head` (the exact HEAD commit), and the root files the check read from that
        commit. A kept pass (below) is identified by that commit's tree, so the same check from the request folder
        or from its full checkout is one pass.
      - **Cleanup on every exit.** The checkout is removed when the check ends, on a pass, a refusal or a could-not-run,
        and its worktree entry is pruned. A removal that fails is one fault line, `full-tree-cleanup`, naming the
        path, and it never changes the check's verdict.
      - **An empty own diff is not a pass** (Coord-land #47602; ADR 0219). A request with own commits whose own
        diff is empty, from the base `ccwuji status` reports to HEAD, has had those commits put under its merge, as
        a refresh can leave them. Nothing of its own would be checked. So tool-check could not run, exit 2. It names
        the own commits and the base, and records nothing: no pass with `no file to check`. A request with no own
        commits at all is unchanged: it has nothing to join (SPEC v5.5 §5 step 3).
      - **As built** (land's tool-check-full-tree, 1e92831c0; Coord-land #47519; ADR 0212 amendment 1).
        - The checkout is `git worktree add --detach` of the zone clone at the request folder's HEAD, read before
          the check, in a temporary folder whose name starts `dan-tool-check-`. Nothing is copied into it.
        - The record's `commit` and `checked_head` are that HEAD, and its `tree` is HEAD's tree. Its `root_files` key
          lists the `[land] root_files` present in that commit, in manifest order. An in-place run has no such key.
        - Unsaved work in the request folder is refused, exit 2, before any checkout, and nothing is recorded.
        - Cleanup force-removes the worktree, discards the temporary folder, and prunes when the removal failed.
        - Only the sparse request folder named by `--wo` takes the full tree. Every other folder runs in place.
      - **An unreadable HEAD cannot be checked** (Coord-land #47519, Kong; ADR 0212 amendment 1). When the sparse
        folder's HEAD cannot be read, there is no commit to check out. The check then could not run (exit 2,
        `tool-check: REFUSED: the check could not run: <why>`) and records nothing. It never falls back to the
        partial tree, which is the check Bob's ruling replaced.
      - A full request folder (not sparse) is checked where it is, as before. First it prints the `[land] root_files` the repo has and the top lacks
    (`missing_root_files`, which `codeteam-land zit` also uses; globs are expanded on the repo's disk) as
    `tool-check: <top> lacks <files> that the repo has`, and the check goes on. Then, when no `check_command` is set, a rule
    file `<rules>` missing at the top means the check could not run. It then runs `cctao check --json --rules <rules> --base <base> <paths relative to the top>`
    there, with no time limit. It looks for `cctao` on `PATH`, then at `~/.local/bin/cctao` (searched only when a home is known).
    With no paths, in a request folder (one a work order record names) under `cctao`, it passes the files the
    request's own diff adds or changes (`own_check_paths`: the non-deleted files of `git diff <base> HEAD`, both
    sides of a rename read as their surviving side); an own diff with no such file passes without running `cctao`
    (`tool-check: clean: the request's own diff adds or changes no file`, mode `own diff: no file to check`). With
    no paths anywhere else it checks the whole tree. The `--added-lines` retry uses the same paths. This is the
    path run SPEC v5.5 §5 step 1 accepts.
    When `[land] check_command` (a non-empty list of strings) is set, that argv runs in the top instead of `cctao`, with each
    `{base}` replaced by `<base>` and no paths, with no time limit either; its exit
    codes, JSON report and stderr are read as `cctao`'s.
    A tool-check limited to some paths is recorded only when those paths cover every non-deleted file in the
    request's own diff.
  - **Exits.** tool-check exits 0 when it passes, 5 when `cctao` (or `check_command`) exited 5 (an engine failed; passed through), and 2 when the check could not run for any other cause. A rule finding never refuses (SPEC v5.5 §5 step 1 and §28 step 2; vmnkkuot#135; ADR 0272). `cctao`'s 0 passes
    (`tool-check: clean`). `cctao`'s 4 (only security errors kept): the findings are recorded with `record_tool_findings`
    and it passes (rule 12: a security finding never refuses). `cctao`'s 1 (a kept quality error; `cctao`'s exit 1 wins over
    4, so a run with both exits 1): the findings, security ones included, are recorded, printed as warnings and
    counted, and tool-check passes with exit 0.
    `cctao`'s 6 (a repository rule covers nothing; `cctao`'s precedence is 1, 5, 3, 4, 6, 0) is recorded and passes like 4,
    provided the report's `covers_nothing` is a non-empty list and it holds no quality `error` finding (1 ranks above
    6, so such a report contradicts itself); otherwise that 6 could not run. A security `error` finding on a 6 is
    recorded and printed, and the run passes (rule 12).
  - **Could not run (never clean; exit 5 when `cctao` exited 5, else exit 2):** `cctao` exits 2, 3, 5 or any code other than 0, 1, 4 and 6; `cctao` is in neither `PATH` nor `~/.local/bin` (the message is `cctao is not on PATH nor in <home>/.local/bin`, or `cctao is not on PATH nor in ~/.local/bin (not searched: no home known)` when no home is known), or
    fails to start; `cctao` is to run (no `check_command` is set) and the rule file `<rules>` is not at the top (the message is `<rules> missing at the repository top`); `check_command` is not a non-empty list of strings, or its run fails to start; the git top level cannot be found; stdout is not a JSON object whose `exit` is an int (a bool is
    not one) equal to `cctao`'s code; a 6 whose `covers_nothing` is absent, null or empty, or whose report holds a quality `error`
    finding; or finding the base fails (`git merge-base` fails or cannot start), or finding the key or
    recording raises any exception, the recorder's `ValueError` included. In the cases before the record call nothing
    is recorded.
  - **The rule file and the base.** `<rules>` is `[land] check_rules` (default `tao.toml`), a path relative to the
    top. `<base>` limits the findings to lines added since it: the request's own lines, never a partner's or the
    zone's. It is read from the first `land/wo` record (sorted by name) whose tree is the top
    (`lib/dan/landing/checks/context.py`, `tool_check_base`; land #42999, ADR 0174):
    - **A record with a `zone`** (a v5.5 request folder). When the request's partners are named (§17), the partner
      merge base `ccwuji status` reports; none read is a refusal. Else, when HEAD's history holds a merge that
      `zone/<zone>` lacks (`git rev-list --merges HEAD --not zone/<zone>`, a partner merge), the record's `base`, else
      its `zone_boundary`, that heads one of those merges; `ccwuji status` failing, or neither heading one, is a
      refusal naming the cause, since the zone merge-base would charge the partner's code to the request. Else the
      zone guard's request base (`dan.hooks.zone_guard.request_base`, through the zone ports' `request_base`): the
      merge-base of HEAD with `zone/<zone>`, or, when the folder's Wuji record carries a `base`, the newer of that
      merge-base and HEAD's merge-base with `base`. None from it (a git error, an unreadable record or `base`, or two
      bases not in line) is a refusal naming the cause. So the check and the guard read the request's own lines from
      one function (house rule 1; vmnkkuot#23; ADR 0272).
    - **A vanished folder is not retried** (creator #55669; vmnkkuot#106 and #147; ADR 0273 amendment 1). A
      `ccwuji status` refused because a folder vanished is a refusal at once, as above, with no retry, whether the
      folder is the request's own or a sibling's. Until Wuji's folder-gone outcome (Wuji ADR 0179) is installed,
      land knows the case by the `no folder at <path>` line, the missing-folder text check it has now. Once it is
      installed, land reads exit 3 with the JSON `outcome` `folder-gone` and `folder` the path, a removal under
      lock included, and never the line. `lib/dan/landing/folders/wuji_status.py` keeps the text check and drops
      its retry.
    - **A record with no `zone`**: its `zone_boundary`, when that is a non-empty string.
    - Else, in the integration folder, the `base` of the waiting landing record (G7: the landing record's base, not
      `git merge-base`); else `git merge-base HEAD <base>` run in the top, `<base>` the manifest's `base` (`main` by
      default). Each refusal here is "could not run", exit 2. `cctao` reads only the files
    under the rule file's folder and reports paths relative to it; on `cctao`'s run `tool-check` makes each finding's path
    relative to the top (`report_at_top`) before it records and prints; `check_command`'s paths are used as given.
  - **Output** (stdout): on `cctao`'s 1, 4 or 6, each `error` finding in report order as
    `<path>:<line> Reason: <rule> <what> (<kind>)`, or `<path> Reason: ...` when its line is null; then each
    `covers_nothing` entry as `<rules> Reason: <rule> covers nothing (rule-file)`; then the verdict line
    `tool-check: passes with security findings only (recorded: <IDs or none new>)`, `tool-check: REFUSED: cctao found a
    quality error (recorded: <IDs or none new>)` or, on 6, `tool-check: passes with rules that cover nothing
    (recorded: <IDs or none new>)`. When the check could not run, the last 12 lines of the check's stdout, then the last 12 lines of its stderr (when the check ran), each indented two spaces, then
    `tool-check: REFUSED: the check could not run: <why>`.
    When cctao's stdout is not a JSON object whose `exit` equals its exit code, the REFUSED line's why is `cctao's
    report is not a JSON object with exit <code> (tool fault)`, printed after the last 12 lines of cctao's stdout
    and then its stderr.
  - **The key** the findings are recorded on (`land/findings/<key>.json`): `--wo` when given and non-empty; else the
    work order whose `land/wo` record's tree is the top level; else, in the team's integration folder with a landing
    waiting for a verdict, the first member's change ID (the change itself for one squash); else the top folder's
    name. Each row's `zone` is still its path's fix-forward owner (as above), so the FIX-FORWARD goes to that zone's coordinator.
  - **A kept pass answers the same check** (Coord-zonetool #46948, Orc-Dan #46919; ADR 0210). On the `cctao` path, a
    clean run in a request folder with a clean HEAD keeps its pass. The record holds:
    - the HEAD tree;
    - the base;
    - a digest of the rule file;
    - `cctao --version`;
    - the paths it checked, relative to the top.

    A later call answers from that record, prints `tool-check: clean (kept pass at <tree>)` and exits 0, when HEAD
    is clean, the tree, base, rule digest and version all match, and every path it is given is one the kept pass
    checked. Any other call runs `cctao`.
    - **A call with no paths** (Coord-land #47459; ADR 0210 amendment 1). In a request folder it checks the
      request's own committed changed files (ADR 0202), not the whole tree. So its kept pass records that list as
      the paths it checked. A later call with no paths matches it at the same tree and base, which fix the same own
      diff. A call that names paths matches it when each named path is in that list. So zone-check's call, naming the
      request's own files, is answered from the pass that `tool-check --wo` kept. A no-paths run outside a request
      folder checks the whole tree and records that.
    - **Why both callers meet.** Zone-check gives a clean request folder's command the request's own committed
      changed files (above, "In a request folder"), and `tool-check --wo` checks exactly those. So the check that
      `make zone-test-one` reaches is answered from the pass `tool-check` already kept, and nothing is checked twice
      (charter, always true 7).
    - **No silent pass.** A path the kept pass did not check, an uncommitted edit, or a changed tree, base, rule
      file or version always runs `cctao`. A team with `[land] check_command` is never answered from a kept pass
      (Coord-land #46149). The other programs in a compound `ZONE_CHECK_CMD`, such as aimodel's syntax check, still
      run on every call, since only `tool-check`'s own part is answered here.
  - On v5.2-flow teams Stage 5's recheck already runs `compile_steps` on M, so the slot runs there with no change.
- **`codeteam-land <m> findings [<change>] [--open] [--zone <z>] [--json]`** lists findings as v5.4 does. A named
  key resolves to its full change ID by prefix; a key that matches no published change is used as given (so
  `findings validation` still works). A finding with a change ID prints `change <first 12 of the change ID>` where a
  v5.4 one prints its work orders.
- **`codeteam-land <m> findings-count [--zone <z>] [--until <time>] [--json]`** counts, on demand, every finding in
  `land/findings/*.json` (any state) and every finding of every round in the well-formed
  `land/sent-back/<change_id>.json` records (approved since or not). `send-back` keeps every round in that file: the
  top-level fields are the latest round, and an optional `earlier` list holds the prior rounds oldest first, each
  `{commit_id, zone, findings, time, previous_approval}`, plus `dropped` when that round was dropped; a file without `earlier` is one round. It refuses (exit 5,
  naming the file, nothing written, approval kept) when the existing file is not a sent-back record. One file is read
  by `bin/land_v55/sent_back_record.py` (None when unreadable, not JSON or malformed, a malformed `earlier`
  included), its rounds by `sent_back_records.py`, which `sent_back_open` reads through: `findings` lists a round's
  findings until an approval of the round's zone (published or not, or an old-form one of its change) is at or after
  that round's time, a later round's non-null `previous_approval` counting as one. A round carrying a `dropped` entry is not listed; its `previous_approval` still closes the earlier rounds. It
  prints four lines: `findings <total>: land/findings <n>, sent-back <m>`,
  `by kind: ...`, `by Reason: ...` and `by raiser: ...`, each `<name> <count>` ordered by count descending, then name.
  Kind and raiser are a findings record's `kind` and `by` (`also` is not counted); a sent-back finding counts as kind
  `(none)` and raiser Kong. The rows `record_tool_findings` files are counted with the rest, raiser `cctao`.
  Reason is the first `Reason: <tag>` in the finding's `what`, the tag a leading letter followed by letters, digits,
  `_` and `-` (so a rule id such as `secret2_x` counts whole); `(none)` when there is none.
  `--zone` keeps one zone's; `--until` keeps records dated at or before an ISO 8601 time (no offset is local time; one
  that does not parse is refused); a sent-back round is filtered by its own zone and time. No findings prints `no findings`; `--json` prints `{"total", "findings",
  "sent_back", "kind", "reason", "by"}`. It writes nothing (no cache, index or lock) and loads the team without
  creating `land/queue`, `reviews` or `wo`. It reproduces the objective's tatertot baseline method (objective 1.2)
  (`bin/land_v55/cmd_findings_count.py`, `finding_counts.py`).
- **`codeteam-land <m> backfill-wos --since <time> [--dry-run]`** (`bin/land_v55/cmd_backfill_wos.py`) fills `wos` into each
  `v55-published.jsonl` row published at or after `<time>` that lacks it; prints `<line> <zone> <change_id> <wos JSON>`
  per row; with `--dry-run` the record is not written; otherwise it runs under the landing lock, refuses while a landing
  waits, and replaces the record in one step.
- **`codeteam-land <m> reviewed <change>`** marks the review of that publish done: only a name in `owners(team)` may
  (`CODETEAM_SESSION` required). It appends `{"time", "change_id", "by"}` to `land/v55-reviewed.jsonl` and prints
  `<change ID>: reviewed by <name>`.
- **`codeteam-land <m> layers --change <change> [--json]`** lists the layer violations new at the published commit:
  those found at it and not at its parent (keyed on from, to and the manifest path without its line). The text line
  names `<commit> (new since <commit[:10]>^, change <change ID>)`; `--json`'s `ref` is the commit. It reads the
  dependency manifests (Package.swift, Cargo.toml) only at the change's commit and its parent, never the landing ref,
  and wins over `--ref` and `--feature`. The `[layers] order`
  is read from the team manifest at the commit (and the parent's from the manifest at the parent), by the manifest's
  path relative to the repo. Outside the repo, the manifest on disk is used; in the repo but absent at the commit or
  the parent, that side has no order and no violations (so with the parent missing, every violation at the commit is
  new; with the commit missing, it prints `no [layers] order in <manifest> at <commit>: nothing to check`)
  (`bin/land_v55/manifest_at.py`). With no order at the commit, `--json` prints that same text line, as every no-order
  case does. `--feature` is unchanged.
- **`codeteam-land <m> layers`** without `--ref` checks `integration` under `[land] v55` (where land-change lands on
  integration and there is no landing branch), and `landing` otherwise.
- **`codeteam-land <m> squash <zone> [--fixes <id>]... [-m <message>]`** names the findings the squash fixes
  (`--fixes` repeats). Each id must be an open finding, checked before the ZIT lock is taken; one that is not exits 1 with
  `squash <zone> --fixes <id>: no open finding <id> (see findings --open)`. A `slow#N` id must instead be an open
  slow-tests follow-up in `land/slow-tests.json` (the zit slow flag below); one that is not exits 1 with
  `squash <zone> --fixes <id>: no open slow-tests follow-up <id> (<path to slow-tests.json>)`. The ids are recorded in
  `land/v55-fixes.json`, keyed by the squash's change ID, in order and without duplicates, after any ids a withdraw held
  under the key `zone/<zone>` (the withdraw bullet below), which move onto this squash's entry and leave that key; a rework keeps the change
  ID, so it keeps them.
  The squash's message, or a rework's `-m` message, carries the `Doc-Level:` lines of the commits it replaces
  (`origin..zone/<zone>`, which on a rework is the squash out and the work since it, read once under the ZIT lock):
  after a blank line, one line per document the squash changes (`squash_paths`; the general line without a path counts as one document), at the highest
  level (`patch` < `minor` < `major`) over those commits and the message together, skipping a line the message already
  states (`with_doc_levels`, called by `cmd_squash`); a line for a document one commit changed and a later one restored is left out. A rework without `-m` passes no message and adds no line (ccwuji remakes the squash from its caller text). On v5.4 the docs pass reads the squash's description and
  the landing's own `--doc-level`, not the replaced commits; on v5.5 `land --doc-level` still records a level for its work order and `stated_levels` reads it together with the `Doc-Level` lines of
  the squash's own commits (the highest wins; with none the level is patch, or hand when the version was changed by hand), so a replaced commit's line would otherwise be lost.
  A squash leaves the zone where it is and does not wait for request folders open on the zone's work
  (`codeteam_jj.squash`). stdout is `squash <change> <commit>`, or `rework <change> <commit>` for a rework; exit 1 when ccwuji
  refuses the squash or rework (a conflicted one among them: none is made), and 2 for a zone a landing set holds (`zone_set`),
  before anything is made. A squash or rework that returns first widens the zone folder, best effort,
  to the zone's folder paths at the new commit under the ZIT lock it
  already holds (`widen_zone_folder`).
- **The close.** When that squash is published, its entry in `land/v55-fixes.json` is read, and each id still
  open gets `state` `closed`, `fixed_by` the change ID and `closed` the time; the publish prints
  `closed <id> (fixed by <change ID>)` for each (S-29 item 3). Its `slow#N` ids are closed through
  `close_slow_followups`, with `closed_by` the change ID and a NOTE to the team's designer, and each one closed is
  printed `closed slow#N (fixed by <change ID>)` after the findings. Each id is settled on its own (vmnkkuot#98;
  ADR 0272). An id closed now, or closed earlier by the same change, leaves the entry once every close has returned.
  An id that could not be closed (missing, unreadable, or not open) stays recorded, with one stderr line,
  `finding <id> fixed by <change ID> not closed: <reason>`, for the next publish's retry. Ids recorded for the change
  since stay. When the change keeps ids, the landed squash keeps a `commit/<squash>` snapshot of them, so the retries
  take those ids and not a later rework's. After its own entry, every publish retries each leftover entry of another
  change already published (its change ID has a row in `land/v55-published.jsonl`), in the file's order, through
  `close_fixes`, printing `closed <id> (fixed by <that change ID>)` for each id closed; the map is read under the
  findings lock, released before any close, and entries of changes squashed but not yet published are left alone. A
  retry that fails is one stderr line, `findings fixed by <change ID> not closed: <error>`, and its entry stays for
  the next publish to retry. An error reading or writing the records is one stderr line, and the publish goes on.
  Exit codes are unchanged.
- **The withdraw.** `codeteam-land <m> squash-withdraw <zone>` holds the withdrawn squash's entry in
  `land/v55-fixes.json` under the key `zone/<zone>`, after any ids already held there, once each, since the withdrawn work stays on the zone
  (`drop_fixes` in `bin/land_v55/drop_fixes.py`, under the findings lock, inside the withdraw's ZIT
  lock; no file or no entry: no write). The zone's next squash carries the held ids onto its own change ID ahead of its own `--fixes`
  (`record_fixes` in `bin/land_v55/record_fixes.py`), so the findings and slow-tests follow-ups the withdrawn squash named stay open until that squash is
  published; the held key is never closed by itself, since a publish's leftover pass reads only keys a row of `land/v55-published.jsonl` names. An error
  reading or writing the record is one stderr line, `squash-withdraw <zone>: <change ID> withdrawn, but its fixes entry
  was not carried to the zone's next squash: <error>`, and the withdraw stands with its exit unchanged.
- **The after-publish NOTE** for each zone goes to that zone's coordinator as `zone_coordinator` names it (the
  orchestrator for `orc`, S-9), not to `Coord-<zone>`. The NOTE goes to every zone `reach` names for the landing's
  changed list from the recorded base, by path reach over that list alone (`bin/land_v55/publish_landing.py`; it never follows the
  `[land] test_owners` map): the reach G7 uses when `g7_owner_zones` gives None, without G7's code-read view join (the zones that hold a changed file and every zone whose
  package depends on one by path, or that names it in `deps`; by path a changed test file that a zone owns reaches
  every zone tied at the longest owned entry, and a changed file that matches a `[land.contracts]` pattern also reaches that pattern's
  consumers), except the publishing zone. A failure of `reach` is one stderr line, `publish NOTEs not sent: <error>`,
  and the publish goes on.
- **The validation finding's REQUEST** (`open_validation_finding`) asks, on v5.5, for the fix in the zone's next squash (`codeteam-land <m> squash <zone> --fixes <fid>`). It is opened for real failures only: load failures are sorted out first.
- **Validation results (Stage 7).** A failing Jin validation run records its result (`fail`) and its tests; a
  passing one records result `pass`.
  A validation run that recorded no test is written as `could not run` with detail `ran nothing: the suite recorded
  no test`. It is never a pass, files no finding and starts no bisect. That commit waits until origin moves, as an
  unproven row does; a tool-fault `could not run` row stays due every tick.
- **Validation platforms.** Validation rows carry a platform; older rows without one are read as macOS. Due and retry decisions are made per platform. For a commit, `stage6_passed` requires the newest row for each platform present in that commit's history to pass, with every listed test passing or classified as load; it requires at least one row, but does not itself require a row for every configured platform.
- **Validation load failures (SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311).** One path serves v5.4 and v5.5
  (`validate_one`, `run_validation_tick`, `due_validation` and `stage6_passed` in `bin/land_v55/core/validation/`;
  the rest one file each under `bin/land_v55/`). When a run's result is fail or hung, `validate_one` hands the row to
  `sort_failures(team, a, C, row)` before the row is written; each failed or hung test except `suite` is sorted:
  - **Rule 1, history.** `load_history` finds the newest validated commit P at which the test passed (rows without a result, skipped runs and
    runs that could not run passed over; a run that does not list the test counts by its own result); `changed_since`
    lists the files changed P..C (`git diff --name-only --no-renames`, so a rename counts both paths; none when git
    cannot say, which leaves the test to rule 2); when none of them is in the test's Stage 2 reach (`touches_test`: a
    folder step `<group> tests (<folder>)` by `reaching_tests` alone; any other name by `reach` of its zone, orc
    reached by any change), the test is a load failure.
  - **Rule 2, one rerun.** Otherwise `rerun_alone` runs the test once more, alone, after the suite, through `check_at`
    with its own `suite` and `log` (`<C>.rerun-<8 hex>`): a steps tier as its tier suite with `--only <name>` (today a
    folder step), another tier through its `rerun` command (`{test}` is the name, shell-quoted). pass: a load failure. fail or
    hung: a real failure. No way to rerun, or any other result: a real failure.
  - A load failure gets test result `load` and `load_rule` 1 or 2, files nothing and sends nothing, except rule 4's
    one request; it gets one line in `land/load-failures.jsonl` (`LOAD_FAILURES_FILE`; `append_load_log`, read by
    `load_log_rows`). A real failure is filed as before (`apply_validation_findings` gets only the tests whose result
    is not `load`; an open finding for a load-failed test is left as it is), and `bisect_blame` gets the sorted row.
  - **Rule 3, never a hold.** A fail or hung row whose only failures are load failures becomes result `pass` with
    `counted_as_passed`, and `stage6_passed` takes a `load` test as passing, so a load failure alone never holds a promote; an open finding
    filed for that test earlier still refuses a v5.4 promote (`promote_validated` -> `stage7` -> `check_promotion`,
    through `unfixed_failures`) until it closes.
  - **Rule 4.** A test's third load failure sends its owning zone (`validation_zone`; to `zone_coordinator`) one
    REQUEST, `LOAD-FAILURE <name> | zone <zone> | ...`, asking it to remove the test's dependence on time
    (`load_fix_request`). It is the only one ever for that test; later load failures go to the log only.
  - **Rule 5, no run.** `run_validation_tick`, before the Stage 6 admission, starts no run at C when every file
    changed since the last passing run P is neither product code (not a `docs_only_suffixes` document, not a test
    file by `test_globs`) nor a validation test (`folder_kind` `validation`, or under `[land] validation_tests`,
    default `tests/validation`) (`unchanged_since_pass`); `due_validation` lets such a commit past a reserved host.
    P is the last validation run that passed and ran tests. A skipped run, or a pass that recorded no test,
    validated nothing and is never P.
    `skip_validation` appends `{time, commit, result: "pass", seconds: 0, tests: [], skipped: true, last_pass}` (plus
    `v54` off the lab) to `validation-results.jsonl` and a `skipped run` log line; the skipped row is a passing row for the promote
    under v5.4 (`promote_validated` -> `stage7` -> `check_promotion`); under v5.5 no promote runs, and G8's
    `publish_landing` calls no validation check.
  - **The log.** One JSON object per line, each with `time`, `kind`, `rule`, `reason` (a sentence naming the rule and
    citing SPEC v5.5 Stage 7 step N, creator #7311) and `commit`. Kinds: `load failure` (+ `test`, `zone`,
    `run_seconds`, `test_seconds`, `load_average`, `passed_at` (rule 1; null for rule 2), `load_failures`, the count
    so far); `real failure` (+ `test`, `zone`); `fix request` (+ `test`, `zone`, `load_failures`); `run counted as
    passed` (+ `tests`); `skipped run` (+ `last_pass`). `load_average` is the tier machine's one-minute load
    (`os.getloadavg` on a local tier, `sysctl -n vm.loadavg` over ssh on a mac tier, `cat /proc/loadavg` over ssh through
    `tier_host` on a wsl tier), null when it cannot be read.
- **A validation tier with a shell (`shell = "wsl"`; `tier_host`, `bin/land_v55/core/validation/tier_host.py`).** The tier's
  settings (`[land.alphallm]`) may set `shell = "wsl"` and `distro` (default `Ubuntu-24.04`). Every host step then
  runs inside the distro: `ssh` sends the command on stdin to `wsl.exe -d <distro> -- bash -l -s`, and `check_at`
  pushes with `--receive-pack="wsl.exe -d <distro> -- git-receive-pack"`. `disk_check` records `{"skipped": "wsl tier: no
  free-space measure"}`. An unknown `shell` value, or a `shell` key on a local tier, refuses where `alpha_cfg` reads
  the tier (`tier_host` dies with a message naming the tier); with no `shell` key nothing changes. The tier's
  `toolchain_fp` key pins its toolchain fingerprint, which `toolchain_fp(a)` returns for a wsl tier in place of the one
  hashed on this Mac, and which land-check compares with the one it computes on the tier. `check_at` for a wsl tier
  with no `toolchain_fp` returns result `toolchain` before the push, with detail `wsl tier <host>: no toolchain_fp
  pinned; pin toolchain_fp = "<fp>" in its settings`, `<fp>` probed from the tier's clone (`probed_toolchain_fp`: 16 hex
  characters, hashed over ssh with the PATH and pipeline of `REMOTE_CHECK`); when the probe fails the detail says the
  fingerprint could not be probed. A mac tier and `REMOTE_CHECK` are unchanged.
- **The validation finding's owner** (`validation_zone`, bin/codeteam-land): after its fixed rules (a name that is a
  zone, `tests <zone> (<dir>)` -> that zone, the suite, the validation folder and the repo folder steps
  `integration tests (<folder>)` and `validation tests (<folder>)` -> `orc`), an optional `[land] test_owners` names a repo-relative JSON file
  of shape `{"lanes": {"<zone>": ["<test name>", ...]}}` (aimodel: `tests/lanes.json`); when it is set and a zone of
  the team lists the failing test's name, or for a dotted module name its last dot-separated part (`tests.test_x`
  matches `test_x`; `bin/land_v55/mapped_test_owner.py`), that zone owns the finding (two or more such zones: `orc`), before
  the path lookup. A missing, unreadable or malformed file is one stderr line and the path lookup decides. The path
  lookup (`bin/land_v55/path_owner.py`) takes the zone with the most specific owned entry holding the test's path
  ("." counts least, globs match as the guard matches them); when two or more zones own it equally it goes to the
  orchestrator (`orc`), never the first match, and no owner is `orc` too. A name is read as a dotted Python module name
  too (`pkg.mod.test_x` as `pkg/mod/test_x.py`) only when every dot-separated part is a Python identifier and the
  last part is not a file extension (`py`, `ts`, `tsx`, `js`, `mjs`, `swift`, `rs`, `sh` and the like;
  `bin/land_v55/is_module_name.py`); the most specific entry holding either form decides. Any other name (a path,
  or a file like `check.test.ts`, which keeps the zone whose glob matches it) is read as given (Orc ruling #6998).
  The same lookup names the zone of a migration move row's recheck finding (`share/codeteam_recheck_owner.py`).
  Under `[land] v55` a batch's validation failure goes to the zone of the squash that land's bisect names
  (`bisect_blame`, `bin/land_v55/bisect_blame.py`; the answer is built by `bin/land_v55/bisect_answer.py` and applied in
  `bin/land_v55/core/validation/open_validation_finding.py`, which keeps the `bisect` record on the finding). When the
  bisect cannot split the batch (several squashes landed at the breaking commit, or it is undecided and several
  squashes share the failing commit), the finding goes to `validation_zone`, the lookup above, with every member named in
  its text. With no bisect answer, a failure at a commit one squash alone published goes to that squash's zone
  (`published_zone`), and a batch's commit falls to `validation_zone`.
  G7 reads the same map to pick its zones (see G7's commands).
- **The zit slow flag (G4; R-35 item 1, production D463).** `codeteam-land <m> zit <zone>` (`zit_passes`) hands each
  step result to `bin/land_v55/zit_slow_tests.py` `zit_slow_tests(team, folder, zone, results)`, which flags the
  steps when their run time totals over 900 s. Each record a step's `zone-test: ... ; record <path>` line names gives a row
  (`record_row`): its start (the record's `time`), its end (start plus `seconds`) and, when `build_seconds` is a number, its
  build. `slow_tests_flag` measures the union of the rows' run intervals less each build, so steps side by side count once. A
  `BuildClock` counts SwiftPM and Cargo reported durations only on their whole completion lines after colour is stripped and trailing whitespace removed: SwiftPM's `Build complete! (...)` begins at column zero, and Cargo's `Finished ... target(s) in ...` has its usual four-space indentation. Completions inside a recognized pytest or Cargo captured-output section do not count; only that section's own tool's closer ends it. Xcode build-phase timing is separate and does not apply those capture or colour rules.
  A record that cannot be read, or whose time is before the second the step started in, is not the step's run. A step with none
  keeps its own row (zone-tool's `ran` when the step reports it; `step_run_seconds`). A row from the `stage2_record`
  fallback, where the build-queue wait cannot be known, reports no run time, so queue time is never counted as test time
  (slow#31 counted 34.7 min of queue for 3.5 s of tests; land 122cd8e7f; Orc-Dan #39468; ADR 0170).
  The step's build-queue wait rides on its first row as `queued_s`. It logs
  `{"time", "zit": "zone/<zone>", "commit", "slow_tests": <flag>}` to `land/landed.log`, opens or finds the zone's
  follow-up `slow#N` in `land/slow-tests.json` (none is opened within `REPEAT_HOURS` of a closed one on the same slowest step), sends the zone's coordinator, when one is opened, a REQUEST (`slow_squash_request`) that
  asks for the fix in the zone's next squash, closed by `codeteam-land <m> squash <zone> --fixes <id>`, and sends
  the orchestrator a `SLOW TESTS zit zone/<zone>: G4 tests ran ...` NOTE. It never holds: the zit still passes or
  fails on its tests. `report_slow_tests` takes a keyword `request` (default `slow_followup_request`) for the
  REQUEST text.
- **G7's commands (R-39).** `codeteam-land <m> land-change` lists the landing's files with
  `bin/land_v55/landing_list.py`: the changed files plus the CodeGraph blast dependents that are not test files
  (production's `is_test_file` with `[land] test_globs`); by path a changed test file reaches every zone tied at the longest owned entry, and a
  changed file that matches a `[land.contracts]` pattern also reaches that pattern's consumers.
  A `Cargo.lock` in no zone's scope whose reach cannot be read (no base, a side that does not parse or is missing,
  or no workspace manifest) runs every zone present in the tree and writes one
  tool-fault line (tool `ccdan`) to the shared log, once per folder and reason. A changed crate no zone holds adds no
  zone and widens nothing: the lock still reaches the zones of the crates that are placed (ADR 0279). When the shared reach answer also reports an unplaced cause, including an unowned crate, landing records the unplaced entry and fault and sends the orchestrator a request; a partial answer keeps its placed zones. The shared
  `unscoped_reach(tree, path, base, docs, owners, *, ports)` returns `(zones, cause)`: a set of reached zones, or
  `None` when reach cannot be placed, and a cause or `None`. A changed lock with unplaced packages retains its
  placed zones and reports `unplaced-package:<sorted names>` as its cause. A lock absent from the tree reaches no zone. For a missing non-lock file, an unreadable or no-base cause from the reach port is retained. A deleted lock's base read distinguishes a missing lock from an unreadable lock.
  `bin/land_v55/g7_commands.py` `g7_commands(team, folder, base, paths)` returns first the check slot's step for the
  landing's zones (S-54; the zones that depend on them, Orc's g7-dependent-zones, moot fact b2ba0f61; SPEC v5.5 §8 step 3 does not name the check slot):
  `g7_check_step` (`bin/land_v55/g7_check_step.py`), one `codeteam-land <manifest> g7-check <zone>=<folder> ...` step
  over the distinct folders of those zones (one step per folder when `ZONE_CHECK_CMD` is empty, since `make check`
  alone takes no folders), labelled `compile <zone>, ... (<folder>, ...)`, run with `ZONE_CHECK=1` and the manifest's
  `ZONE_CHECK_CMD` (`check_slot_command`) pinned in front of it; none when the team's `ZONE_CHECK_CMD` is empty and it has no `make check`. A manifest with no `ZONE_CHECK_CMD` key at all in `[env]` gets no default: the check slot refuses, naming the team and the missing key `env.ZONE_CHECK_CMD`, with a non-zero exit and no traceback, and the landing does not go on without its check (creator BUG #46174; Orc-Dan #46642; ADR 0205). An empty key is a make-only team's setting, and creator sets it so in team setup. And
  `g7_commands` adds none when `[land] check` is `""`. When the zones are `g7_owner_zones`' (not None), the check slot gets them joined with `reach`
  from base over the changed paths that are not documents (`docs_only_suffixes`, default `.md`): for a code file, the zone
  holding it and every zone whose package depends on it, directly unless `[land] reach` is `"chain"`; for a test file a
  zone owns, the zones tied at the longest owned entry, and no dependents; and the consumers of a `[land.contracts]`
  path. `reach` runs only then, and only when such a path exists, else the slot gets the zones as they are. When
  `g7_owner_zones` gives None, the slot gets the zones `g7_commands` took from `reach` (joined with `_code_read_view`'s
  when a code-read document is among the paths), not joined again. The integration steps below use
  the zones unjoined, joined with the reach of a changed `Cargo.lock` or workspace `Cargo.toml` (SPEC v5.5 §8 step 2), so
  that the crates depending on the change get their integration steps (land's g7-cargo-pin-tests, 7bee09430; ADR 0183). `compile_steps` is the only production caller of `check_slot_steps` (its `zone-tool check <folder>` steps),
  which shares `check_slot_command` with `g7_check_step`.
  Then come the integration steps those zones reach with `share/codeteam_zone_steps.py` `zone_steps` (D491, called,
  not copied, S-12): without `[land] rit_selector` each zone runs its integration group over the roots the files
  reach; with it a zone that owns a changed non-document file runs that group and every other reached zone only its
  RITs (`share/codeteam_rit_steps.py`).
  - **A reached lane with loose tests runs its root run** (ADR 0264; Designer-Dan #57958). G4, G7 and recheck plan a zone's integration
    steps with the same `zone_integration_steps`. Whether the kinds switch is on or off, a lane with no `test` command whose owned
    tests lie in none of its integration roots has no root for a changed file to reach, so when its zone is reached
    it gets the one root run G4 gives it (`root_run_step`, class post). The `test_folder` root-selection helper excludes
    folders with a `fixtures` path component. Recheck also reports a failing no-step reason
    when a reached zone holds an integration test but no step was built for it. Narrowing is still by zone: a lane that is not reached runs nothing.
  - **A reached zone that selects nothing** follows G4's whole rule (SPEC v5.5 §6 step 2; G4's
    `selected_nothing_cause`; ADR 0264 amendment 1). It has selected nothing when G7 builds no step for it, or when
    every step it ran exits 0 with `NO TESTS` as its only verdict (`g7_empty_selection`). Then it fails G7 when it holds a
    test file of the kind G7 asked of it, and passes when it holds none. That kind is its integration tests, or only
    its RITs when `[land] rit_selector` narrows a zone that owns no changed file to them. This holds for a team whose
    gates have not switched to Jin 2.0. On a `jin = 2` team, G7 is one `ccjin prove` with no steps, and its exit 0
    passes even when nothing needed to run (SPEC v5.5 §1 principle 8, "The exits"; ADR 0264 amendment 2).
  - **A runner stopped before tests is not blamed on a squash.** A failed or hung G7 step with no evidence that tests
    ran is a runner fault when stopped by exit 124, a signal exit, HUNG, or the corresponding last zone-test summary.
    It is recorded in `g7_refused`, not `g7_failures`, and the batch waits for a rerun. When tests ran, failure
    attribution follows the ordinary rule.
  - **Cargo changes reach test roots.** Root reach uses the base when selecting affected crates from changed Cargo
    manifests and lockfiles, and reaches roots at or below those crates. When Cargo reach cannot be determined it
    reaches every candidate root.
  The zones are `g7_owner_zones`' (`bin/land_v55/g7_owner_zones.py`) when the team sets `[land] test_owners`: the
  sorted owners (`path_test_owner`'s answer, or on a tie every zone whose own list names the test: the map is asked with the file stem, or with the whole path when the stem has a dot, as in `check.test.ts`) of the tests `codegraph affected` names, from `index_root`'s index (the folder's, else `team.repo`'s), for the non-document paths and of the
  changed test files among them, joined with the `[land.contracts]` consumers of any path that matches a pattern (when every path is a plain
  document there are no tests, so the zones are those consumers alone, possibly none, not None); a
  test the map lists under two or more zones runs every one of them. It gives None, and the zones are production's
  reach from the base, when `test_owners` is unset or empty, a path is a code-read document, neither the folder nor
  `team.repo` has a `.codegraph` index (`index_root`), there is no CLI, `team.repo`'s index is read and a code path is missing from `team.repo`, `affected` fails or answers in another shape,
  or a test has no owner or one that is not a zone of the team. When it gives None and a landing's files include a code-read document (a
  document under a `[land] code_read_docs` prefix; one always gives None), the zones are production's reach joined with the reach of the team with no
  `docs_only_suffixes` and the files without the plain documents (`_code_read_view`), and zone_steps gets that team
  and those files (the check slot keeps the real team), so that document reaches its zone's tests as code does, and a
  plain document still feeds its docs-only zone's reach; the plain documents left out
  of the files reach nothing themselves, but with the suffixes off every tracked document is a naming node in
  `share/codeteam_reaching_tests.py`'s `_nodes`, so a document that names a code-read document can pull in the scripts
  that name it: the view can reach more than code would, never less.
  It prints `G7: run these commands in <folder>, and only these:` and then each command, unindented, between a line
  `--- G7 step <i> of <n>: <step> ---` and a line `--- end of G7 step <i> ---`. Each command, printed and stored, is `( export GROUP=integration CODETEAM_TEST_GROUP=integration;
  <command>` with `)` on the next line, so a trailing `#` comment in the step command cannot swallow it; it sets both
  variables as Stage 2 does. The export (not an assignment prefix, which binds to a leading `export` only in bash and
  zsh) reaches every part of a compound command; the parentheses run it in a subshell, so a G7 command run by hand in
  a persistent shell leaves neither variable set.
  `codeteam-land <m> g7-run` (the next bullet) is the other way to run the same steps; on a team that runs ccjin at run time it works them out again first.
  The check steps are returned even when no integration test reaches the landing; with neither it prints
  `G7: no integration tests reach this landing` and returns `[]`. With check steps it prints one line telling Nagatha
  to give each error's `<path>:<line>` (not a warning's) to `land-verdict fail` as a `--failure`, wherever it falls
  (the `G7 check: fails in <folder>` lines name the reached folders the errors fall in; `G7 check: the failure names no
  reached folder` says none does). The verdict sends back the squash of the zone that is the path's specific owner
  (`bin/land_v55/specific_owner.py`: the zone whose longest owned entry holding the path is neither `.` nor empty; a path held only by
  `.` or empty entries, or tied between zones, has none) or, with no specific owner or when its zone has no squash in the landing,
  each squash `unowned_failure` puts on the path (changed lines on it, V55-BATCH-1) and, when none does, files a
  fix-forward for the zone owning the failing code (orc on a tie or with no owner); that failure does not fail the landing, and the members no failure sends back land through G8 on the other steps' verdict.
  The same line says that a check step that prints `the check could not run:` names no code: it sends no squash back,
  so Nagatha holds the verdict and tells the orchestrator (from S-54: a refusal's file:line picks the squash).
  Whenever there are steps it then prints one last line: `G7: give every failure that ran (a check's or a test step's, never a warning)
  to land-verdict fail as a --failure, starting with its <path>:<line> when it has one; a failure that names no place
  lies on no squash: the verdict files it to orc as a finding on the landing's first change, which holds nothing, so
  when no failure names a place nothing goes back and the landing lands through G8. A check that could not run is not
  such a failure: it holds the verdict.` The waiting record
  (`v55-landing.json`) keeps the commands as `"g7": [{"step", "command"}]`. A run that stops before all steps finish retains the failures it did record in `g7_failures`, so a fail verdict can use those diagnostics; a pass still needs the complete run's proof. On a team that runs ccjin it also keeps `"g7_no_checks"` when the landing reaches paths: the reached zones when no integration check covers the batch, else `[]`; `bin/land_v55/g7_steps.py` `g7_steps` works out both, for a single landing and a batch alike (a batch drops the files only comment-only members changed). A comment-only landing or batch has no G7
  lines and no `"g7"`, so it skips the check slot too. In `bin/land_v55/comment_only_squash.py`
  `comment_only_squash(team, commit, base=None)` (the diff is against `base`, else the commit's parent), a changed document under a `[land] code_read_docs` prefix (repo path prefixes,
  default `["roles/"]`; read by `bin/land_v55/code_read_docs.py` `code_read_docs(team, paths)`) counts as code, so such
  a squash is not comment-only and runs G7; `codeteam-land doc-fix` lists such a document as code too and refuses it (a finding that sends the work order
  back), and also refuses every other document under `docs/design/` or `rules/` (fixed folders, not a setting; read by
  `bin/land_v55/doc_fix_crew_docs.py` `doc_fix_crew_docs(team, paths)`, which returns those crew documents and not the
  code-read ones) with `bin/land_v55/doc_fix_crew_refusal.py` `doc_fix_crew_refusal(facts)`: that is not a finding and
  the work order does not go back for them; it is a fix-forward for the file's owner, filed with `finding` once the
  work order has landed under v5.4 (SPEC v5.4:61; doc-fix's facts carry `"v55": False`, as for a team without the
  setting) and after it is published under v5.5 (SPEC v5.5:92, :119; G8). The refusal also names every file doc-fix
  left uncommitted (the crew documents, then the rest of the tree's changes) and tells Kong to revert the spec or rule
  edit and run doc-fix again for the rest. When the tree also holds code, doc-fix prints the code refusal first and the
  crew refusal after it. The Stage 3 review request (`stage3_request`, v5.4) tells the reviewer the same: revert a
  refused spec or rule document in the tree, run doc-fix again for the rest, and file the fix-forward with `finding`
  once the work order has landed (SPEC v5.4:61); G7 and
  `comment_only_squash` count
  the `docs/design/` and `rules/` documents as code only when a team's `code_read_docs` names them.
- **G7's steps run side by side, or one after another on a ccjin team (`codeteam-land <m> g7-run`, `bin/land_v55/cmd_g7_run.py`).** Needs `[land] v55`. It reads
  the `"g7"` list of the waiting record (`v55-landing.json` in the team's folder; the commands `land-change` or `land_batch` stores) and runs
  every step (`step_results`) in the integration folder, at once on a team that does not run ccjin, one after another in the record's order with the check slot's compile step first on a team that does (every step still runs), with the integration group's environment, each
  command as recorded (it exports `GROUP=integration` itself). On a team that runs ccjin at run time (`runs_ccjin`), it first
  works the steps out again (`g7_steps`) and saves them, with `"g7_no_checks"` when the landing reaches paths, so a landing that waited across the team's move to
  ccjin runs ccjin's steps and `land-verdict` commits G7's receipts. That read, rework and save hold the landing lock; any other team
  runs the saved steps and writes nothing, except under `[land] jin = 0`: a record with no `g7` steps (a batch staged
  under Jin) gets its make steps planned (`owners.g7_steps`) and saved under the lock, then run, so g7-run never runs
  zero tests and exits 0 (land c125405e5, creator #39893; Orc-Dan #40004; ADR 0170). A step's `make zone-test-one` submits to the build queue, so
  on a team that does not run ccjin the queue, not `g7-run`, decides how many builds run together. The steps run with no landing lock held: they run for tens of
  minutes, and `land-verdict` takes the lock itself. Each step is printed as it ends: a step that passed or was skipped (outcome `SKIPPED`: its command exited 8, zone-tool's no check to run) with its outcome line alone;
  a failed step (any outcome but `PASS` and `SKIPPED`) with its outcome line, then every line of its output prefixed `  | `, because the
  `<path>:<line>` findings of a check step that `land-verdict fail --failure` needs can sit before the last 30 lines
  `step_lines` keeps. The last line is `g7-run: <p> of <n> steps passed` (`<p>` counts `PASS` steps only: a skipped step proves nothing). Exit 0 when no step failed (a skipped step does not fail), 3 when one
  did; the names of the failed steps are saved on the waiting record as `"g7_failed"`. With no record it refuses (`g7-run: no landing waits for a verdict`); with a record that has no steps it
  prints `g7-run: no G7 steps wait` and exits 0. The printed G7 path (`land-change`'s lines above) is unchanged, except that on a ccjin team g7-run's steps are the ones worked out at run time.
- **The G7 slow flag (S-37 (a)).** `codeteam-land <m> land-verdict`, on a pass or a fail, first runs
  `bin/land_v55/g7_slow_tests.py` `g7_slow_tests(team, folder, rec)`. It reads the integration folder's
  `.test-record*.json` records of the commands `land-change` printed (a command's `--key`, or its `DIR=<d>` word
  with a key whose first words are `one <d>` and group `integration`), counts only records started at or after
  `land-change`, each once. Each record gives a row with its start (the record's `time`), its end (start plus `seconds`) and, when `build_seconds` is a number, its build. `slow_tests_flag` measures the union of the rows' run intervals, so G7 steps that ran side by side count once and serial steps add, and each step's build is left out. A record's `seconds` is the run, build included: zone-tool starts that clock inside the job, after the queue and lock waits. It applies production's `slow_tests_flag` (900 s, R-26/R-35) and, over the
  limit, logs `{"time", "g7": <the squash's change, or a batch's changes joined ", " in approval order>, "commit": <the squash's commit, or a batch's position>, "slow_tests"}` to `land/landed.log` and calls
  `report_slow_tests` with stage `G7` and `slow_squash_request` (its source `wo` is the squash's `zone/<zone>`, or every member's, joined ", "), the same follow-up as G4 (closed by
  `codeteam-land <m> squash <zone> --fixes slow#N`). It is a flag, never a hold, and never raises.
- **`codeteam-land <m> g7-check ZONE=FOLDER ...`** (`bin/land_v55/cmd_g7_check.py`), run by each G7 check step
  (`g7_check_step`, under G7's commands). It runs the pinned `ZONE_CHECK_CMD` once in the current folder as
  `sh -c '<cmd> "$@"' zone-check <distinct folders>` (in the arguments' order), or `make --no-print-directory check`
  when it is empty; a run with no `ZONE_CHECK_CMD` in its environment, as a hand run can be, refuses with one line naming the team and `env.ZONE_CHECK_CMD`, runs nothing and exits non-zero, with `DIR` the folder when there is only one, else `.`. It does not go through `zone-tool check`,
  which prints only the check's verdict lines and the path of its full output. It prints the whole output; on a non-zero exit, one line
  `G7 check: fails in <folder> (<zone>, ...)` for each folder an error's `<path>:<line>` falls in (the longest folder
  holding it; `.` holds every path; an absolute path is read relative to the current folder). A line starting `error`
  opens an error block and one starting `warning` a warning block; places on an error block's lines count, and a line
  that itself begins with `<path>:<line>` (cctao's findings) counts unless its text after the place (past an optional
  `:<column>` and `:`, and any white space) begins `warning`: such a line ends an error block and its places never
  count. When no error falls in a reached folder the step prints
  `G7 check: the failure names no reached folder: it is the batch's (<zones>)`. It sends no message: `land-verdict fail`
  attributes the errors and files any fix-forward. Last, always,
  `G7 check: wall time <s> s`. The step's exit code is still the check's.
- **The approval and its recorded fix (SPEC v5.5 §7.3-7.4, S-3, S-64).**
  - **`codeteam-land <m> approve CHANGE [COMMIT]`** records Kong's approval of CHANGE at COMMIT, which must be its
    current commit (`how` `review`). CHANGE, a change ID or a commit, is resolved once, to its change ID (used only in
    the printed lines) and its current commit; the approval is saved under the zone whose squash out is at that commit
    (`zone_at_commit`, exit 5 when none). Without COMMIT it re-records the approval at the current commit when it is kept
    (below), else exits 3 with `approve <change>: changed since its approval at <commit>; review show
    --since-approval, then approve <change> <current>`. Each approval `approve` saves, here and with `--with-fix`, sends one READY to the integration builder (the `[[assistants]]` entry whose agent is `integration-builder`; a team with none is told nothing).
  - **`show CHANGE --since-approval` on a published change is refused** (`approval/inspect.py`; vmnkkuot#2; ADR 0271).
    An approval is read only while its squash is unpublished, and a published squash is never approved, sent back or
    withdrawn again (SPEC v5.5 §7). So the call exits 5, prints no diff, and writes one stderr line:
    `show <change>: published at <commit>; --since-approval reads an unpublished squash; show <change> prints what
    landed`. `show CHANGE` without the flag still prints the landed diff of a published change.
  - **`codeteam-land <m> approve CHANGE REVIEWED --with-fix FIX`** is run by Kong in the same review, before the
    fold, while his fix is its own change FIX on top of the squash. REVIEWED is the squash's current commit, the
    one he reviewed. It records the approval at REVIEWED, `how` `review-fix`, with `reviewed` REVIEWED and `fix` the
    text of `codeteam_jj.fix_diff` (`git diff REVIEWED <FIX's commit>`), and prints `approved <id> <reviewed> with
    the fix <fix>; land-change holds it until the fix is folded`. FIX's tree is the squash's tree after the fold and
    its parent is REVIEWED, so this text is what the fold adds to the squash. The fix is stored as that text because it is exactly what the keep compares and it stays readable after
    later rewrites of the change. Its refusals, each recording nothing: no REVIEWED, `approve <change>: --with-fix
    needs the reviewed COMMIT`; REVIEWED not the squash's current commit, `approve <change>: it is at <current>, not
    <reviewed>; review it again`; FIX's parent not REVIEWED, `approve <change>: fix <fix> is not on <reviewed>; make
    it a change on top of the squash`; an empty fix text, `approve <change>: <fix> changes nothing since <reviewed>;
    approve <change> <reviewed>`.
  - **`codeteam-land <m> fix-folder CHANGE`** cuts the folder Kong makes his fix in, before `approve --with-fix`.
    CHANGE is a change ID or a commit ID of the squash. It resolves CHANGE with
    `codeteam_jj.current_commit`, then finds the zone as `land-change` and `send-back` do, with
    `bin/land_v55/zone_at_commit.py` `zone_at_commit(team, commit, what)`: the first of `squash_keys` whose
    squash out (`zone_squash_commit`) is at the current commit; none is refused, exit 5 as in `land-change`, with `fix-folder
    <CHANGE>: no zone's squash out is at <commit>`. `dan.landing.folders.squash_keys` is the one list of keys a squash
    out may stand under, each once: `v55_zones`, then each `docs:<request>` key whose request squash ref is live and
    whose work order exists and is a docs cut, then the docs key of each approval record not marked published.
    `zone_for_squash` reads the same list. So a docs seat's squash, which stands under `docs:<request>` and not under
    `orc`, is found by every command that finds a zone from a squash (vmnkkuot#127; ADR 0272). Mail for a `docs:` key
    goes to the orchestrator, since the docs seat works as orc (`zone_coordinator`). A docs squash is refused by `fix-folder`: the docs seat makes its fix in a new docs request. Then, for other squashes, it reads the zone's `zone_folder_paths` (its paths, deps', root_files, the `conftest.py` files above them), whose refusal also exits. Only then does it make the
    parent folder: the folder holding `guard_ledger`'s ledger, with `~` expanded, else `<root>/exchange/<guard>`. A refusal
    before the folder is added leaves no fix folder; a failure after it (a failed sparse set, or the read of the
    folder's commit) leaves the folder; and `fix_folder` can leave a parent folder this made empty.
    It calls `codeteam_jj.fix_folder` with that parent, the change and those paths. It prints `folder: <folder>`, `workspace: <name>`,
    `commit: <commit>` and `change: <change>`; when CHANGE is a prefix of neither the change nor its current commit,
    `<CHANGE> is not the change's current commit; the folder is on <commit>: review it again before approving`;
    then `after the fold, save the folder, then remove it:`, `cd <folder> && ccwuji save "<sentence>"` and last
    `ccwuji folder remove <folder> --actor codeteam-land`. A library refusal exits 1 with `fix-folder <CHANGE>: <error>`; without [land] v55 it exits with `fix-folder needs [land]
    v55`.
  - **The record** is `approvals/<commit_id>.json`: `{commit_id, zone, approved, how, previous}` (no `change_id`),
    plus `reviewed` and `fix` when recorded with `--with-fix` or carried by a re-record, plus `published: true` once published.
    `bin/land_v55/approval_files.py` `approval_files(team)` lists the records with their paths (a file that is
    unreadable or not a JSON object is left out; an old-form `approvals/<change_id>.json`, with no `zone`, is listed
    too). `zone_approvals(team, zone, commit=None)` keeps those of the zone's squash out: each whose `zone` is the zone
    and not `published`, and an old-form record whose `commit_id` is `commit`. `bin/land_v55/approval_record.py`
    `approval_record(team, zone, commit=None)` returns the newest of them by `approved` (a record with a `zone` before
    an old-form one), else None; `approved_commit(team, zone, commit=None)` is its `commit_id`.
    `save_approval(team, zone, commit_id, how, previous, reviewed=None, fix=None)` writes the record, then removes the
    zone's other unpublished records and the old-form record at `previous`; a re-record (`re-record`,
    `re-record-fix`, and S-3's re-record after a zone move) carries the replaced record's `reviewed` and `fix`, and a
    plain `review` clears them. `mark_approval_published(team, zone, commit)` sets `published: true` only on the zone's
    unpublished record whose `commit_id` is `commit`, the published squash's commit (`publish_landing` passes the
    record's commit; `publish_batch` passes each member's commit, for every member before any member's publish), so
    the zone's next squash needs an approval of its own: a waiting approval of that next squash stays unpublished. `drop_approval(team, zone,
    commit=None)` removes the zone's unpublished records and the old-form record at `commit`; `send-back`,
    `squash-withdraw` (through `drop_squash_review`) and `land-verdict fail` (`fail_landing`; `fail_batch`, for each
    failing member with failures of its own) call it.
  - **`bin/land_v55/approvals_lock.py` `approvals_lock(team)`** is a context manager holding an exclusive flock on
    `<team dir>/approvals.lock` for the block only. It serialises an approval's removal (`drop_approval`) with a moved
    zone's re-record (`rerecord_if_approved`), which runs after the landing lock is released, so a re-record cannot bring
    back an approval dropped while the zone moved. G8 (`publish_landing`, `publish_batch`) holds it from its second review
    read through the move of base (the push), so an approval dropped during that window waits for the move;
    `send-back` holds it across its git read of base and its record write, `squash-withdraw` across its git read of base
    and its withdrawal record's write (and again to remove that record when the withdraw fails after that write with the
    squash still out), `sent-back-drop` across its record's read and write, and G6's `check_landing_approval` across the
    re-read and save of a kept approval, before the squash's landing-hold lock is taken. The flock is not re-entrant:
    nothing run inside it takes it again, and the landing lock is never taken inside it (the order is landing, then
    approvals, then the landing-hold lock; that one is never held around either).
  - **`bin/land_v55/commit_on_base.py` `commit_on_base(team, commit, what) -> bool`** is whether `commit` is on the
    team's base branch (`git merge-base --is-ancestor` against `refs/heads/<base>`, base from the manifest, `main` by
    default): git's exit 0 is True and 1 is False. Any other exit is a read that cannot answer: it dies (exit 1) with
    `<what>: cannot tell whether <commit> is on <base>: git merge-base exited <n>` and git's first stderr line after a
    colon when there is one. It takes no lock: its callers hold the approvals lock around it.
  - **The hold.** While the record has a `reviewed` and a non-empty `fix` and the change is unchanged since
    `reviewed` (`unchanged_since`: the fix is not folded in yet), `land-change`'s approval check exits 3 with
    `land-change <change>: held: the fix approved with it at <reviewed> is not folded in yet; fold it into
    <change_id>, then land it again`, writing nothing (the approval stays recorded). In a batch this is a member
    refusal: `land_batch` prints `skipped <id>: it waits for the next batch`, and the batch never lands it; later members still land, except the rest of its landing set, which is held (`held <id>: <skipped id> was skipped; it
    waits for the next batch`). Before the fold a zone move leaves the squash unchanged, so S-3 re-records the approval at the moved
    commit, carrying `reviewed` and `fix`, and the hold still applies.
  - **The keep.** `bin/land_v55/kept_approval.py` `kept_approval(team, zone, approved, current)`, called
    by `land-change`'s approval check, by `approve CHANGE` and by a zone move's report (below), keeps an approval in two ways: S-3, `unchanged_since`
    from the approved commit (`re-record`); or
    the record has a `reviewed` and a non-empty `fix` and what `show` gives for the change since `<reviewed>`
    (`ccwuji rereview <reviewed> <current>`'s lines) is still exactly that fix (`re-record-fix`). Either way the caller re-records it at the current commit through `bin/land_v55/save_kept_approval.py`
    `save_kept_approval(team, zone, change_id, current, kept, approved, *, moved=False)`, which saves it (`save_approval`) and
    prints `re-recorded <id> <commit> (no change since <approved>)` or `re-recorded <id> <commit> (only the recorded fix since
    <reviewed>)`; so after the fold, `land-change` or `approve
    CHANGE` re-records the approval at the folded commit. Any other change voids it as before: exit 3 with the same
    text, and Kong reviews it again. In `land-change`'s approval check (`check_landing_approval`) the re-record runs under the approvals lock
    after reading the approval again: one a `send-back` or withdraw dropped since the first read is refused with exit 3
    (`land-change <change>: its approval at <approved> was dropped; Kong reviews it again`) and nothing is saved.
  - **The keep after a zone move.** `bin/land_v55/report_moved_zone.py` `report_moved_zone(team, key, move, base,
    change_id, approved)`, called by `move_zones_onto`, hands a squash a move reports `"changed"`
    to `bin/land_v55/keep_moved_approval.py` `keep_moved_approval(team, key, move, base, change_id, approved)`,
    which calls `kept_approval(team, zone, approved, squash_commit)` when an approved commit is recorded
    (`approved`, read before the move by `move_zones_onto` with `approved_commit`). Kept: it calls `bin/land_v55/save_kept_approval.py` `save_kept_approval(..., moved=True)`, which saves the approval
    at the moved commit (`save_approval`, how `re-record` or `re-record-fix`) and prints `re-recorded <id> <commit> (moved, no change since <approved>)` or `re-recorded <id>
    <commit> (moved, only the recorded fix since <reviewed>)`, and sends Kong no review request. Not kept, no
    approved commit, or a `JjError` from the check (caught there, so the later zones are still reported): Kong gets the request `<id> of zone/<zone> changed in the move onto <base>; review it: show <id>
    --since-approval`.
  - **A checked-out base refuses the publish** (SPEC v5.5 §9 step 8; ADR 0189). Before the move, the normal and the
    batch publish (`gate.publish`, before `history.publish`) refuse, exit 5 with nothing moved, naming the checkout,
    when a worktree other than the team's live checkout has the base branch checked out, even if clean. The live
    checkout on base is refused when it holds a change the move cannot carry: a tracked change, staged or unstaged, or
    an untracked file at a path the new base adds. `accept-positions` applies the same check to a hotfix move it
    records, and refuses, exit 5, on a checkout the move left stale. The lines below about a dirty checkout that stays
    with a NOTE hold only for a checkout on a detached head.
  - **A clean checkout on base follows without a reset** (`move_live_checkout`, `attached`). A live checkout that was
    clean on base just before the move is detached at the old commit, where its index and files already are, and then
    checked out at the new one, both with `--no-overwrite-ignore`. It is not moved when it changed meanwhile, its HEAD
    or base is not where the publish left it, a tracked file is marked assume-unchanged or skip-worktree, or an
    untracked or ignored file is in the way of a path the new base adds (compared ignoring case and Unicode
    normalisation). Nothing is then reset or discarded: one NOTE gives the reason and the commands to run, and no
    restart runs or is requested. The clean state is not saved, so a resumed publish has none and takes the rules below.
  - **The live checkout.** `bin/land_v55/publish_landing.py` `publish_landing`, which publishes a lone squash (and each
    batch member after `publish_batch`), moves the team's live checkout onto base itself when this publish moved base
    from its recorded position (`move_live_checkout`; a batch member's publish, base already there, leaves it be): a
    clean checkout moves (`git checkout --detach <base>`, SPEC v5.5 §9 step 8), and a dirty one
    stays where it is and gets one NOTE naming its changed paths, except that an unstaged LFS file, smudged or holding its
    committed pointer, whose pointer the base keeps does not make it dirty: it moves with the checkout and keeps its
    content (`lfs_pointer_kept`). When the checkout holds `v2/bin/codeteam2`, the codeteam2 loops running from it then restart (`restart_repo_loops`) only if the diff from the recorded base
    touches loop code (`restart_targets`' `loops`, as in the batch bullet below), or there is no recorded base, or the
    diff or a program file cannot be read. In codeteam's own checkout (`own_checkout`) it also requests the build
    queue's restart (`request_buildq_restart`, with the changed `bin/codeteam-buildq` and `bin/buildq/` files) when
    `restart_targets`' `buildq` is set, or there is no recorded base, or the diff or a program file cannot be read; a
    dirty checkout requests nothing. When the checkout holds `bin/codeteam-land`, it requests the landing runners' restart (`request_runner_restarts`; each runner of that program restarts between jobs) under the same conditions with `restart_targets`' `runners`; a failed request is a NOTE. A failed status or move, a failed restart, or a failed request is a NOTE and never
    raised past the publish. It appends the landing's row to `land/v55-published.jsonl` (`bin/land_v55/published_row.py`
    `published_row`): `{time, commit, change_id, zone, landed}`, where `commit` is the target where base moved and `landed` the
    integration commit its own land made (with `wos`, the work orders `squash_wos` reads: the `Wuji-Request` trailers, or `Request:`
    tokens, of the squash's source commits; absent when they cannot be read), and `no_build` when the landing record has one.
  - **The docs stamp.** On a v5.5 team with `[land.docs]` enabled the stamp is made in the landing, before G7 (or before the publish when G7 is
    skipped), by `bin/land_v55/core/docs_pass/stamp_in_landing.py` `stamp_in_landing` (called first by `wait_for_verdict`): one
    `docs-stamp-<first 10 characters of the landing's position>` commit on integration, made by `ccwuji commit-files` (message
    ending with a `Docs-Stamp-Covers:` trailer naming the change IDs, then `Made-By: codeteam-land`), so G7 tests it; a squash
    a `Docs-Stamp-Covers` trailer in the base's history names is not owed again. It stamps every governed document owed by published squashes no stamp on the base
    covers (`owed_published`). Each stamp is recorded in `land/v55-stamps.jsonl` as
    `{time, name, commit, made_by, covers}`, `commit` null when the owed squashes owed no document or the stamp changed
    nothing. A failed stamp writes a `{time, change_id, docs_stamp_error}` row
    to `land/landed.log` and never holds the publish; its rows are made again in the next landing (a failure after the commit leaves it, and its trailer covers those rows).
  - **The moves record.** `move_zones_onto(team, base, zones, published=None)` keeps `land/v55-moves.json`
    (`MOVES_FILE`), keyed by bare zone name: the put-off zones (`"later"`, or the previous `"conflicted"` value,
    with the same published mark, when a busy pass meets a paused zone; nothing is printed or told for it), the
    conflicted ones (`"conflicted"`), the refused ones (`"refused@<key>: <error>`) and the failed ones (`"failed:
    <error>`) stay listed, and `retry_zone_moves(team)` retries them at each queue-run pass that gets past its
    restart and position checks: each
    listed zone that has a folder or a `zone/<zone>` branch is tried onto base again (one put off, conflicted, refused or failed again stays listed), and a zone with
    neither that holds a failure, a conflicted or refused move or a published mark stays listed, unmoved, until one returns or a publish's zones omit it (a
    put-off one with neither leaves the record). A zone whose squash a running landing holds (the waiting
    landing record names it, from G6 until G8 publishes it or it is sent back, withdrawn or failed by `land-verdict`) is not
    moved: it is kept as `later` (`published: later` when it is the published or a marked zone) and retried each pass,
    printing `zone/<zone>: not moved: a running landing holds its squash; it moves once that landing lets it go` once.
    Every zone's move takes its ZIT lock, then its landing-hold lock (`hold_checked`, the `try_lock` `move_zones_onto` passes), and reads
    `LANDING_FILE` again before it rebases: a zone whose squash a landing took since the first read is kept as `later` the same way.
    After a plain publish, land calls `ccwuji after-publish <published> --move <unpublished>...`, one published
    zone as the positional, never a published zone inside `--move`. A zone whose `zone/<zone>` branch does not hold
    its newest published squash (its last `PUBLISHED_FILE` row's landed commit), whether or not `MOVES_FILE` marks
    it, moves first in an `after-publish` of its own that names it. So does a zone to be moved whose `zone/<zone>`
    branch lacks a zone squash the base holds, with or without a `PUBLISHED_FILE` row: a commit in
    `zone/<zone>..<base>` with the lines `Wuji-Zone: <zone>` and `Wuji-Squash-Of:` and no `Wuji-Squash-Request:` line
    (`dan.landing.moves.squash_on_origin`; a git error reads as none). That covers a squash the base reached outside the
    tool before `accept-positions` gave it a row (vmnkkuot#46; ADR 0271). The one list of zones owed this call, in
    order, is `dan.landing.moves.owed_published`: the zones the record marks published, then the zones with a row,
    then the zones found only by their squash on the base. When a publish's moves fail, the record marks
    the published zone and every such zone. Refusal backoff distinguishes a call naming a published zone from an unnamed call, so an unnamed-call refusal does not by itself back off the named published move. Rewrites of the move record preserve an existing published mark.
    A moved zone leaves the record and its folder, if it has one, is widened
    to its zone's folder paths at the new base (`widen_zone_folder`; best effort, but it waits with no deadline while ccwuji's folders lock is busy), and `move_zones_onto` removes a
    record left empty; `publish_landing`'s raise path (below) can write `{}` when it keeps nothing, and the next pass
    past its checks removes it when its checks pass (when the library refuses, it stays). Before its first move, `move_zones_onto`
    records each zone it is about to move as `failed-after-publish` (with the published mark, `published: `, for the
    published zone, zones missing their newest published squash and zones already marked), so a command that dies mid-moves leaves them for `retry_zone_moves`; its
    final save takes those values as its own. A failure prints `zone/<zone>: failed: <error>` and sends
    the orchestrator `NOTE move of zone/<zone> failed: <error>` unless the record already holds that same failure for
    the zone; a pass that puts the zone off in between replaces it, so the same failure after that is sent again.
    `moves_record(path)` is the one reader of the record (for `move_zones_onto`,
    `publish_landing` and `retry_zone_moves`; each call reads it once, so a retry pass reads it twice): a missing or unreadable file, text that is not JSON and
    JSON that is not an object all read as `{}`, with no exception for those cases; so a damaged record is replaced by
    the next write, and `retry_zone_moves` on one moves no zones and removes it when its checks pass (when the library refuses,
    it stays for the next pass). When the moves raise after a publish, `publish_landing`
    replaces the record with the folderless failures it held and, for every zone with a folder or a branch,
    `"failed-after-publish"` for the zone whose move raised and for zones already failed, and `"pending"` for zones
    whose moves had not started. The library does not say which of the zones a raising `move_zones` call had locked
    was the one that raised. So each of those zones is read against the base: one whose `zone/<zone>` is already at
    the published base is written `"pending"`, and the retry finds it moved and drops it; the rest are written
    `"failed-after-publish"` (Coord-land #47623, Kong; ADR 0209 amendment 1). The process then exits 1 with `<step> <change>: moves after the publish failed: <error>; every zone with a folder or a branch is
    retried at the next queue-run pass that gets past its checks, and a failed zone with neither stays listed until
    one returns`. On
    both paths one snapshot of which zones have a `zwt/<zone>` folder or a `zone/<zone>` branch (`zone_movers`), taken by the caller, decides each zone, and
    `bin/land_v55/folderless_failures.py` `folderless_failures(zones, movers, previous)`, which reads no disk,
    keeps a listed zone outside that snapshot that holds a failure, a conflicted or refused move, an interrupted move or a published mark (a string starting `"failed"`, `"conflicted"`, `"refused"`, `"pending"`, `"running"` or `PUBLISHED_MARK`) as it is, with no print and no NOTE,
    until a pass finds its folder or branch and moves it or a
    pass's zones omit it; a put-off zone with neither leaves the record. After the moves, `publish_landing` cleans
    no zone folder: no `make clean` and no `make clean-builds` (SPEC-build-output-clean §2).
- **A landing is a batch (rule 13, SPEC v5.5 §8, Bob 2026-11-17).**
  - **`codeteam-land <m> land-change [CHANGE] [--all]`.** With CHANGE it lands that one squash as before (exit 2 for a landing set's member: see Landing sets). With no
    CHANGE, or `--all`, it lands every approved squash that waits as one batch: `bin/land_v55/batch_queue.py`
    `batch_queue(team)` lists the squash out of each v5.5 zone with a folder that has an approval (`approval_record` of the zone, at the squash's commit for an old-form record; a zone whose
    squash is divergent does not queue, nor does one whose squash's change ID is held: a held squash counts as unapproved), in the order of the approval
    record's `approved` time (ties by change ID; a landing set's members queue together, see Landing sets). None waiting prints `nothing to land: no approved squash waits`
    and exits 0; one waiting is exactly `land-change <it>`. CHANGE with `--all` exits 2 with `land-change: name a
    change or --all, not both`. A waiting landing refuses, naming every waiting change ID.
  - **G6 for a batch.** `bin/land_v55/land_batch.py` `land_batch(team, change_ids, conflicted=None, zones=None)` lands each member in order
    (through `land_under_zit_lock`) holding no ZIT lock: `squash_out` is asked in `team.repo`, reads the squash change ID and resolves it to its commit, then reads the change ID again, which must still match (a withdrawn change ID is retired and never returns, SPEC v5.5 §7 step 6). Then, under the zone's landing-hold lock (`landing_hold_lock`: an flock on `team.dir/v55-hold-<zone>.lock`), it writes the member into `LANDING_FILE`, reads the squash commit again and merges; a commit that moved, a merge that raises and a conflict take the member back out of the record. A member whose change ID no longer matches or whose approval no longer holds prints `skipped <id>: it
    waits for the next batch`, and the rest go on; only a skipped member's own landing set waits with it (see Landing sets); a conflicted member is sent back to its zone (`conflicted <id>: back to zone/<zone>`,
    `refuse_conflicted_landing` with `go_on=True`) and the rest go on (a skip lets them too; a skipped or conflicted landing set member also
    takes its set's landed members off: see Landing sets); each landed member prints `landed <id> on
    <integration> at <position>` and the waiting record is saved after each, with `changed` (one landed: that member's own
    files; two or more: the landed members' own files in member order, each once). After the last
    member it reads the landing's change list once (`landing_list` over base..the final position), so the list is
    printed once per batch; it is the `changed` of the record `land_batch` returns, which its caller saves. It exits 0 when anything landed, else 2 when any conflicted, else 3.
  - **The waiting record of a batch** (`v55-landing.json`, two or more landed) is `{"batch": [member, ...],
    "position", "base", "changed", "time", "g7" | "no_build"}`: `changed` is the landing's change list over base..position (`landing_list`), and
    each member is `{"change_id", "commit", "zone", "position", "changed"}` (its own files, plus `"v55_set"` for a landing set member), with `no_build` when it
    is comment-only. One landed keeps the single record's shape. `bin/land_v55/landing_members.py`
    `landing_members(rec)` returns `rec["batch"]`, or `[rec]` for a single record. `waiting_landing(team)` returns
    the list of change IDs waiting for a verdict (`[]` when none).
  - **G7 once per batch.** `bin/land_v55/wait_for_verdict.py` `wait_for_verdict(team, change, rec, folder,
    step)` prints one set of G7 commands for the union, less the files only comment-only members changed (a
    comment-only member adds nothing to it); when every member is comment-only the batch publishes at once (only when the whole diff from
    the record's base to integration's tip is comment-only too; the publish then passes `comments_only=True`). It
    prints `batch: <n> squashes wait for one verdict: <id> ...`.
  - **`codeteam-land <m> land-verdict [CHANGE] pass|fail [--failure TEXT ...]`.** CHANGE is optional and may be any
    member's ID; the verdict covers the whole batch. The G7 slow flag runs once per batch, naming every member. When a hand back-out takes members' recorded G6 positions off integration, `land-verdict` refuses (exit 5), names each member that left and saves the remaining members marked added, without G7 evidence, or removes the record when none remain. A pass then waits for a `g7-run` after that mark. While a G7 run holds the record it refuses (exit 5) and leaves the record as it is. A pass on a landing Wuji already published (`wuji_published` finds base equal to integration) finishes it instead: `publish_batch` or `publish_landing` with `published=<commit>`, which records no evidence, takes no approvals lock and publishes nothing again, then runs every after-publish step, the live checkout moving from the record's base. It refuses, exit 3 with the record left waiting, when G7's receipts commit is not integration's. **The heads remote gets the published base** (creator #62697, amended #62702; ADR 0288). On a pass, and again on a pass that finishes a landing Wuji already published, land-verdict pushes the exact published base commit to the heads remote as `refs/heads/<base>`, never forced, and reads it back. When the read-back is not that commit it exits 1, naming the remote, the commit and what it read back, and keeps the record, so the retry pushes again without running any test again. The remote is the one `heads_remote` reader's (above; vmnkkuot#25; ADR 0273). When that reader names no remote (`local_only`, or `heads_remote = "none"`), or names `origin` (the default when unset), the push is skipped: `origin` is ccwuji's to move. When finishing a landing already published by Wuji, land reads `origin` back and refuses if it does not hold the published commit, without pushing it. On pass, `bin/land_v55/publish_batch.py` `publish_batch(team, rec, folder, step, g7_passed=False, comments_only=False, no_new_failure=False, published=None)` moves the
    base once and, when base moved from its recorded position, moves the team's live checkout onto base when its
    working copy is clean (`move_live_checkout`: `git checkout --detach <base>`); a dirty checkout stays where it is and gets one NOTE naming its changed paths, except that an unstaged LFS file,
    smudged or holding its committed pointer, whose pointer the base keeps does not make it dirty: it moves with the
    checkout and keeps its content (`lfs_pointer_kept`). When the checkout holds `v2/bin/codeteam2`, it then restarts the codeteam2 loops running from it (`restart_repo_loops`) only if the diff
    from the recorded base touches loop code (including runtime Python files under `lib/dan/` and these current or retired paths in `restart_targets`: `bin/codeteam`, `share/codeteam_launchd.py`, `share/codeteam_runner_jobs.py`,
    `share/codeteam_detached_wo_branches.py`, or a file under `v2/codeteam2/`, `v2/bin/`, `bin/land_v55/session/` or
    `share/codeteam_launchd_`), or when there is no recorded base or the diff or a program file cannot be read. In
    codeteam's own checkout it also requests the build queue's restart (`request_buildq_restart`, with the changed
    `bin/codeteam-buildq` and `bin/buildq/` files) under the same conditions with `restart_targets`' `buildq`; a failed
    request is a NOTE. When the checkout holds `bin/codeteam-land`, it requests the landing runners' restart (`request_runner_restarts`; each runner of that program restarts between jobs) under the same conditions with `restart_targets`' `runners`; a failed request is a NOTE. Then it records each member as published in order (its `land/v55-published.jsonl` row, `published <id>`,
    fixes closed, NOTEs and review through `publish_landing`). A refused publish (the base moved, or a member sent back or withdrawn after it landed, `unapproved_members`) resets the batch. A member so found leaves with its set partners and its zone is told; the rest land again from G6 and publish through G8 with no second G7 (`reland_rest`). If none of the rest lands again, the publish refuses, exit 3. A single landing so found is refused with base unmoved, exit 3 (`publish_landing`). A refused move of base names `land-change --all`. Each member's record carries `review_commit`, its own squash commit, so its review request
    (`bin/land_v55/ask_review.py` `ask_review`) reads that member's change (`git diff <commit>^ <commit>`), not the
    batch target.
  - **Fail on a batch.** `bin/land_v55/fail_batch.py` `fail_batch(team, rec, folder, failures)`:
    `bin/land_v55/placed_failures.py` `placed_failures` first files each `--failure` that does not start
    `<path>:<line>` to orc through `g7_fix_forward` (before integration or any member changes, so it is filed even when
    every member goes back), and only the placed ones go to `failing_members` (none placed: no member fails).
    `bin/land_v55/failing_members.py`
    `failing_members` gives each placed failure first to the squash of the zone that is the path's specific owner
    (`bin/land_v55/specific_owner.py`), else (no specific owner, or its zone has no squash in the batch) to the members
    `unowned_failure` names (changed lines on the failing path); it returns those members' failures and the failures no
    member matched, which
    `unowned_failure` has filed through `g7_fix_forward`, or found already open. `bin/land_v55/reset_batch.py` `reset_batch` puts integration back on base; `fail_batch` then
    drops the approval (`drop_approval`) of each failing member with failures of its own (a set partner keeps its own) and
    sends back only the failing members and their set partners in the batch (see Landing sets) (`failed <id>: integration back on <position>; back to zone/<zone>`). The rest (every member when none fails) are
    re-merged in order (`land_batch`: a member skipped there waits, and the later ones go on, except the rest of its landing set: see Landing sets) and published through G8; G7 does not run again for them.
  - **A failure of a landing (a batch, or one squash) (V55-BATCH-1, Bob's rule)** whose path has no specific owner, or whose owner's zone has no squash in the landing, is decided by
    `bin/land_v55/unowned_failure.py` `unowned_failure(team, folder, rec, failure)` alone (the second tier). The failing test's path is
    every `<file>:<line>` in the failure text (the test's file:line first, then its stack) plus, with a CodeGraph
    index in the folder, or in `team.repo` when the folder has no `.codegraph` (a symlink, broken or not, counts as
    one; the repo's index is read with the same relative paths), the innermost function enclosing each frame and each
    CodeGraph callee of the test's function (`_path_ranges`). The root is chosen in one place,
    `bin/land_v55/index_root.py` `index_root(team, folder)`: the folder when it has a `.codegraph` and `team.repo`
    otherwise (a `.codegraph` in the folder that cannot answer never falls through to the repo's).
    `bin/land_v55/function_ranges.py` `function_ranges(team, folder, path, line)` reads
    `<root>/.codegraph/codegraph.db` read-only and gives the innermost function or method whose start..end lines
    (inclusive) enclose the line: `[]` when none does, `None` when the index cannot answer (a symlinked `.codegraph`,
    no db, a `.codegraph` or db that cannot be checked, such as on a permission error, since `host.os.path` answers
    False then, a sqlite error, or the file not indexed). `bin/land_v55/failing_test_callees.py`
    `failing_test_callees` asks `codegraph callees -p <root>` with a large `-l`, and is `None` unless the answer is
    whole by `share/codeteam_codegraph_complete.py` `codegraph_complete`: at its top level and in every definition,
    not truncated and listing at least its total. A member is on the path when one of its diff hunks
    (`bin/land_v55/squash_hunks.py`
    `squash_hunks`) overlaps one of those functions. Without a CodeGraph index in either place, or
    when a CodeGraph call cannot answer, the frames alone decide, by file: a member is on the path when its own diff
    (`squash_hunks`, not the record's `changed`) changed a file a frame names, and it prints `no CodeGraph index in
    <folder>: matched on the failure's stack frames alone`. Every member on the path goes back with the failure by
    file:line. None on the path: nothing goes back for it, and
    `bin/land_v55/g7_fix_forward.py` `g7_fix_forward(team, rec, where, failure)` files a finding by `G7` in
    `findings/<first member's change ID>.json` (severity 2, kind test, `zone` the file's fix-forward owner,
    `bin/land_v55/fix_forward_owner.py`: the one zone whose longest owned entry holds it, `.` counting least, so a path
    only one zone's `.` holds stays that zone's; `orc` when none does or on a tie) and sends one REQUEST starting
    `FIX-FORWARD <fid> |` to the owner's coordinator (`finding-drop` withdraws it). It prints
    `no squash in the batch lies on <file:line>'s path: back to zone/<owner> as <fid>`; this failure alone holds nothing back: the members no failure sends back publish (a batch's rest through G8, or the squash when no failure lies on its path). An
    open `G7` finding with the same `<file:line>` instead prints `<file:line>: fix-forward <fid> is open for it; no
    second fix-forward is sent` and files and sends nothing. With `where` None (a failure that names no place, from
    `placed_failures`) the owner is `orc`, `where` is `G7`, and the REQUEST goes to the orchestrator; it prints
    `placeless G7 failure (<failure>): to zone/orc as <fid>`. An open `G7` finding at where `G7` with the same text
    instead prints `<failure>: fix-forward <fid> is open for it; no second fix-forward is sent` and files and sends
    nothing.
  - **Fail on one squash.** `bin/land_v55/fail_landing.py` `fail_landing`: `placed_failures` first files each failure
    that does not start `<path>:<line>` to orc, as on a batch; `land-verdict fail` with no `--failure` exits 2 before the G7 slow flag; so does a fail whose record's `g7_failures` is missing or empty, before the base run, with the landing left waiting. When no
    failure names a place, or the squash owns no failure (its zone is no placed failure's path's specific owner and its changed lines lie on no such failure's path; `failing_members`), the base run decides (`off_path_failure`); otherwise
    integration goes back on base, the squash's approval is dropped (`drop_approval`) and the squash goes back to its zone's coordinator with only the failures it owns.
    A base proof that Jin refuses (exit 3) stops the G7 base comparison. The land sends creator a NOTE, `Jin cannot
    run, for creator: G7 base comparison at <base>: <Jin's refusal>`, and exits 1. When the refused proof is the
    first one, before placement, the landing stays waiting. When it is the comparison's own proof (no failure was a
    base suspect), integration is already reset onto base and the landing record removed before the stop. The base
    proof at the base commit runs once per fail-landing or fail-batch: a base suspect's proof is passed to the
    comparison, which proves only when it has none.
- **Landing sets (SPEC v5.5 §17).** `land/v55-sets.json` (`SETS_FILE`) holds `{NAME: {"members": [{"zone", "wo"},
  ...], "named", "g4": {}}}`. An existing record may still hold `squashed`; nothing reads it.
  - **`codeteam-land <m> set NAME ZONE:WO ZONE:WO ...`** (`lib/dan/landing/folders/set_command.py`) records no
    squashes. The command holds the set lock across its read, release and write, including `--end`. **`set NAME --end`** exits 2 when members are given or for a name `SETS_FILE` does not hold (`set
    NAME: no such set`). Otherwise it releases each live member request's folder (`release_set_folders`: a record
    whose request has partners (`request_partners`) is released. When its folder is a git work tree, ccwuji `folder
    release` takes every partner merge off it (SPEC v5.5 §17 step 8), and one line `set NAME: <wo> drops its
    partner merge <partner> in <tree>` is printed for each partner. When its tree is not a git work tree it prints
    `set NAME: <wo> not released: <tree> is not a git work tree`. A release that conflicts keeps its partners and
    prints `set NAME: <wo> keeps its partners: its release conflicts in <tree>`. Otherwise the record loses
    `v55_set`, `partners` and `merge_parents` and is saved, printing `set NAME: <wo> taken out of the set`; a
    record with no partners is left as it is). Each member's released or kept outcome is recorded before the next
    release; a kept member retains its partner metadata. An unjoined partner holds the whole release. Otherwise
    `end_set` retires the set record under `land/sets/<name>.retired.json`, printing `set NAME: ended`, even when a
    release conflicts; exit 3 names those requests. If the set is replaced during release, the new set is kept.
  - **Set release and landing.** A member is released at its zone-push close and its request folder goes; the set stays live. At G6, `land_batch` ends the set through `end_set` once every member zone has a squash in the landing carrying that set, retires it to `sets/NAME.retired.json`, and records it in `ended_sets` in the landing record. `accept-positions` does the same for squashes accepted in one move. A G7 back-out restores each set in `ended_sets` unless its name or a member zone is live again.
  - **`codeteam-land <m> accept-positions`** (`dan.landing.positions.accept` `accepted_publications`): a landed
    squash that base reached outside the tool gets its PUBLISHED_FILE row. A request squash with `Wuji-Change-Id` and `Wuji-Zone` trailers is recorded with that zone; whether it queues a docs job follows the docs-seat rule. `approve` and `land-change` accept a `docs:<request>` squash when the request's live, retired, or landed record identifies it as a docs cut, even if the live work-order file is gone.
    `accept-positions` records a commit on base's first-parent line that has no `Wuji-Change-Id`/`Wuji-Zone`
    trailers (a hand hotfix) as a published change. Its change id is the commit sha. Its zone is the one zone that
    owns all the files it changes against its first parent, or `orc` when they belong to several zones or none. The
    row queues a docs job with those files, and findings can be filed on the sha.
  - `land/v55-holds.json` (`HOLDS_FILE`) holds `{change_id: {zone, by, at, because}}` (`land-hold CHANGE`), keyed
    by change ID, so a hold outlives a re-recorded approval, a rework and a move.
  - **`wo-cut ZONE WO`**: `wo-cut` first prunes stale git worktree registrations. `wo-cut <wo> --with <partner>...`
    is refused, exit 1, before anything is made (no folder, no record, no zone branch, no ccwuji call), unless the
    cutting zone and every `--with` zone are zones of one recorded set (SPEC v5.5 §17). The refusal names both ways
    on: name a set (`codeteam-land <m> set NAME <zone>:WO <partner>:WO`), or cut without `--with` and wait for the
    partner to publish (§19). The missing-partner warning on a cut advises `--with <partner>` only when one set
    holds both zones; otherwise it names the set step. A set member cut is refused, exit 1, without making a folder or record, when a partner member holds its own copies of the cutting zone's commits outside the zone tip and its published squash sources whose patches already match commits on that zone. The refusal names the copies and member, then the member's join in its own folder and `tool-check --set NAME`; rerun its tests before joining if it moved. For a bare-zone partner it instead names the partner coordinator's squash and then the set check. Unmatched partner commits do not refuse the cut, and the refusal moves no other member.
    A cut with partners records `ccwuji status`'s base as both `base` and zone boundary. When `ccwuji status` gives
    no base, the cut is refused: the folder it added is removed, the work order record is put back as it was before
    the cut, and `wo-cut` exits 1 with `wo-cut <wo>: base not recorded: <reason>`, also naming the folder when it
    could not be removed.
    Every record it makes holds `cut_paths` (the paths as given, None for the whole zone, beside the expanded
    `paths`, so a widen re-expands them) and `zone_boundary`: the zone commit the request's
    own commits sit on, so `<zone_boundary>..HEAD` is its own commits
    (`bin/land_v55/zone_boundary.py`). `wo-cut` sets it to `base`. Each `join` records it again from the zone commit read
    under the ZIT lock, through `zone_boundary(rec, zone)`: a request never joined (no `joined` in its record) gets the zone commit; for
    a request joined before, the recorded boundary stays when that zone commit is one of the request's own commits, or
    when the request has own commits and all are already on the zone, and otherwise it becomes the zone commit. A record with none reads `base` in its place until a `join` records it. The zone folder's add or widen, the request folder's add and its widen each wait with no deadline while ccwuji's folders lock is held (`ccwuji_folder_retry`).
  - **`join WO`** (`lib/dan/landing/folders/join.py`) first runs `bin/land_v55/carry_receipts.py`: on a team that runs ccjin (its manifest sets `[land] jin = 2`), when every path git's status lists is under `validation/jin/`, they are saved with one
    `ccwuji save receipts` naming each path, and the join brings that commit with the request's commits; a folder with any other unsaved change is not saved and join refuses it as
    uncommitted, and a refused save fails the join (exit 1). Then, under the zone's ZIT lock, `codeteam_jj.join` brings the request's last commit onto the zone and the record is saved with `zone_boundary`. It prints `joined WO:
    zone/ZONE`, followed when partners exist by ` with ` and the request folder Wuji status partners, each as `ZONE/REQUEST` or `ZONE` and the first eight characters of its joined commit, separated by comma and space; it exits 0, or 4 when the zone folder's sync failed. A set member join holds the set lock from the stale-pin check through the join, before the ZIT locks; a zone outside a set takes no set lock. A set changed before the lock is taken refuses with exit 3 and nothing moved; join again. A moved pin is named with its recorded and current twelve-character IDs and the set-check command. The request folder stays: the join removes
    nothing, writes no `removed_by`, and keeps the record live, marked "joined". The folder goes at the request's
    close (SPEC v5.5 §5 steps 4 and 6): the tool removes it after the zone's passing `zit` and the zone push's
    read-back, with no `folder-remove` by hand, and the join's keep ships only together with that close (ADR 0262
    amendment 1). A request rebased onto a moved zone exits 3 (`moved WO: rebased onto zone/ZONE; run the request's tests again, then join again`; its tests run again first), a conflicted one exits 2 (`conflicted WO: resolve, test, join again`, or `moved WO: rebased onto zone/ZONE with conflicts; resolve, test, join again`, then each conflicted commit with its paths); both keep the folder. After a failed G4, the fix is a new request
    cut under its own name from the zone's newest commit; `wo-cut ZONE WO` of the failed request is refused
    (`work order WO exists`) while its folder is there.
    A set member whose folder no longer holds a partner's side (as ccwuji resolve leaves it) and whose join then
    conflicts is refused, exit 3, with nothing moved, naming the partner: `refused <wo>: partner <zone>/<wo>
    conflicts and <folder> is off its side; nothing moved; resolve with the partner, then join again`. A member
    that is behind its zone and conflicts still gets exit 2.

    For a rewritten producer side (SPEC v5.5 §17 step 5), Land pins the original request base, tip, producer inputs and
    zone tip in the work order before the Wuji join. It verifies that the moved base contains the expected producer
    sides and that the request's own tree diff matches its original diff or the portion still outstanding on its zone
    before recording the new base and boundary. A replay touching the request's own paths is previewed for conflicts
    and patch equivalence first. A conflict is surfaced to the coordinator; an unproved direct `joined` answer is
    refused with exit 3, the pin kept and the coordinator named, since the zone may already have moved. A newly made
    pin is released after a refusal that left the folder and zone unmoved; otherwise it remains for verification on
    retry. A changed HEAD on the original pinned base is refused for coordinator recovery.

    After verification, Land carries a passing tool-check only when the own patch still matches, the replay's changed
    paths do not touch the own diff, and Ting can establish that their reach is unaffected in both directions. This
    includes paths changed between each old and new producer tip and between the old and verified bases. Unreadable
    reach prevents carry. A carried check permits a rejoin; if that moves the request again, the replay's carried
    check does not cover the second move and a fresh check is required. An already verified join with unchanged
    request and zone tips can answer joined without repeating the join.
- **Test tier environment.** Landing sets `TIER=zit` for ZIT commands and `TIER=rit` for RIT commands, overriding a manifest environment value so test caches can distinguish the tiers.
- **zit's exits and restore** (`folders/zit.py`, `folders/restore_zone_folder.py`). A live set naming a zone whose commits name no waiting member request is refused with exit 5, naming the set, members, named requests and the join or set step to take. A member of a retired set with no partners runs alone and prints the retired set's name. `codeteam-land <m> zit <zone>`
  runs the zone's tests under the ZIT lock and writes the G4 row from the tests alone. A pass stands for squash
  whatever the restore does. It exits 0 on success or 3 on a test failure, with the test cause; a restore fault
  then also writes its fault line.
  After a set run's tests, `zit` restores the zone folder outside the ZIT lock, taking the lock again for each try.
  A restore refused by a held Wuji lock is tried again every 2 s, is never killed, and the pass stands. When the
  wait reaches the team's lock-wait deadline (`[land] lock_wait_deadline_s`, 1800 s by default, SPEC v5.5 §28 step
  3), one tool-fault line is written naming the holder at that moment, or the last holder seen if the try at or
  past the deadline succeeds. A shorter wait writes no line. A lasting refusal that is not about a lock, after
  green tests, is a tool fault: one fault line, `zit <zone>: REFUSED: zone folder not brought back to its zone:
  ...`, exit 5.
- **Landing lock deadlines.** The landing lock reads the shared manifest deadline; a timeout writes a fault and refuses the step before its protected block runs, naming the holder pid when it can be read. A missing or local checkpoint remote on an enabled save-push writes one fault line and does not invoke save-push; setup does not pass the missing remote name on to Wuji.
- **Zone checkpoint pushes.** A standing combined set ZIT pass can push the tested zone tip as well as a standalone pass: its recorded zone tip must still match and every partner's current tree must match its recorded tree. Push evidence marks the pass `combined` and records the partners, or marks it `standalone`. To close a joined request after a zone move, the tested tip must contain its joined commit or the copy named by Wuji's `refs/wuji/replayed/<zone>/<commit>` record; patch equality alone does not close it. If a zone branch push is refused as non-fast-forward, the replay ref is named from the first merge base of the tested tip and the local base branch at push time. If that base-named replay ref is also refused as non-fast-forward, land tries a sibling ref named for both that base and the tip; it never forces the base-named ref. A missing merge base or a failed push or read-back leaves the requests unclosed. When zone-push keeps a closed request's folder because a removal step refuses, the kept line and its fault include that step's exit code and message. Zone-push, docs-close and cleanup output and fault records redact credentials from remote names and git errors; closed-request remote evidence is redacted too. Save-push output and fault reasons likewise redact credentials, while git and Wuji receive the original remote.
- **zit removes no request folder before the read-back.** A joined request's folder goes at its close, which follows
  the passing run's zone push and its read-back, automatically and in the same step (SPEC v5.5 §5 step 6; ADR 0262
  amendment 1).
  The idle sweep (`review/idle_sweep.py`) leaves alone every folder whose record is open.
- **`bin/land_v55/zone_folders.py` `zone_folders(codeteam, t, lanes) -> list[Path]`**: each lane's standing worktree (`lane_wt`), then on a v5.5 team each folder in `<root>/zwt`, sorted; loaded by path, given bin/codeteam's namespace.
- **Kinds in zit and G9 (D494, D495).** `codeteam-land <m> zit <zone>` (`zit_passes`) runs the zone's integration
  steps with `team_env(team, "integration")`, in the folders `test_folders` lists (Coord-land #47634, land's
  kit-swift-children 62f8945b8, creator #47376, Orc-Dan #47407; ADR 0220). Those are each zone root that holds a
  `Package.swift`, `Cargo.toml` or `pyproject.toml`, followed by every folder beneath it, at any depth, that holds a
  git-tracked one of those files, parents first, each folder once (ADR 0220 amendment 1). A folder whose path below
  the zone root has a `vendor` component, or any component equal to `fixtures` in any case (shared's one guard,
  `is_fixtures_path`; ADR 0282), is left out. Only the part below the root is
  read: a root the manifest names under `vendor/` still lists its packages, since where the root sits is the
  manifest's choice. So zit runs every package of a kit: a
  two-port kit's Swift root and its `rust/` crate, a Swift kit's child packages, and a crate nested deeper, such as
  Moot's `<kit>/rust/schema-migrations`. An untracked build file adds nothing. One reader in shared,
  `dan.paths.kit_crates`, lists these folders for zit and for every other caller (house rule 1), and it covers all
  three build file names. Land supplies `ZONE_TEST_ONE_NO_FANOUT=1` to its zone-test-one steps, so its own root expansion submits each crate once rather than letting make expand it again. This holds for a zone the manifest
  names, except that a lane with no `test` command whose owned tests lie loose, in none of its integration roots, gets one root run at class post instead, whether the kinds switch is on or off (`zone_zit_steps`, `root_run_step`); while the unnamed zone (`orc`) gets its roots from `_unowned_roots` and no `rust/` crate is added; and G9's v5.5 validation (`validate-run` on the base's tip:
  `validate_one`, `check_at`, `run_land_check`) runs, in the default local tier, `codeteam-land <m> validate-suite`
  (`cmd_validate_suite`; on a ccjin team G9 runs ccjin, `ccjin_validate`, not `validate-suite`): the repo's `tests/integration` in group integration and `tests/validation` in group
  validation, side by side, each one `zone-tool test` step (`folder_at_once`) that runs every top-level `.py` and
  `.sh` script of the folder (not `conftest.py` or `__init__.py`) as its own process, at most `os.cpu_count()` at a time; no zone's `make zone-test-one`
  runs. Both read the team manifest's `[env]` (a remote tier is passed only the switch), so with its
  `CODETEAM_KINDS_BY_NAME=1` (the D494 runner, D495's per-team switch, off by default) zone-tool's test-one
  runs only the tests named integration in each zone root for zit, and an unnamed test is a ZUT
  and does not run; with the switch off each zone root's whole folder runs in that group. zit has no
  selector of its own; `validate-suite --only NAME` (repeat the flag) runs only the named steps, for G9's one rerun of
  a failed test (a name that is no step is printed as `validate-suite: no step named NAME`, exit 1, before anything
  runs). `run_land_check` and `check_at` take optional `suite` (in place of the tier's) and `log`; land-check writes
  its log to `$HOME/land-check-logs/${LAND_LOG:-<commit>}.log` on the tier's machine, so a rerun keeps C's log. G9's
  steps use no kinds filter: they run pytest or the script directly, not through test-one.
  Not covered (D495): a lane's own `test` command, a product Makefile's own test-one, a tier's own configured suite.
  With `[land.validate] steps = true`, a run whose output has no `PASS|FAIL|HUNG <name> (<N> s)` line is a setup
  fault (`toolchain`, 'no step lines', naming the suite command). It is never a pass and never 'ran nothing'.
- **ccjin teams at G4 and the landing (SPEC-tatertot-stage5 2, 5.1, 5.4).** For a team whose manifest sets `[land] jin = 2`:
  - **Landing proof.** A landing proof registers its scratch tree as a git worktree of the team repository. Before
    adding it, the proof writes `owner.json` (the landing process's pid and birth time) in the scratch folder.
    Before each proof, every registered `dan-proof-*/tree` whose owner is dead is removed with its registration and
    folder. One with no owner file is removed the same way only once its scratch folder's mtime is more than 24 hours
    old (`OWNERLESS_GRACE_SECONDS`), since a proof's folder exists for a moment before its `owner.json` is written,
    and removing it then would take a live proof's tree (vmnkkuot#144; ADR 0273). An owner file that cannot be read
    leaves its tree and prints one warning. Cleanup
    runs on every exit and never replaces the proof's result. The landing verbs that run a proof (join, zit,
    validate-run, promote, alpha-bisect, migrate, g7-run, land-verdict) exit on SIGTERM or SIGHUP after their
    cleanup, with status 128 plus the signal number and the line `land: stopped (<SIGNAME>); restoring the trees
    and records`.
  - **G4** (`codeteam-land <m> zit <zone>`) (`ccjin_zit`) runs `ccjin run <id>...` in the zone folder, with the team's integration environment, naming the zone's own zone-level checks by id: a lane whose manifest entry has `jin_checks`, whatever its path, runs its `jin_checks.zone` ids; a folder zone runs the zone-level checks of the `jin.toml` files at or under its own folder (`own_check_ids`: in the order of their folder-relative paths, file order within each; dot-directories and the folders of the zones nested in it are not walked). A zone at `.` is a folder zone only when it has no lane record and every lane has its own folder (a glob, or a path other than `.`); any other zone at `.` is named by ids (`own_checks_scope`). After the
    pass, under the ZIT lock, it captures the receipts file set under `validation/jin/` (new, changed and removed
    files, untracked ones included; never from `git diff`), reads the tested zone tip and the left-out paths with git and commits the receipts `receipts: G4` on the zone
    through `ccwuji commit-files` (`commit_receipts`). Any other difference is
    listed by path in the G4 record; it never refuses. A G4 row (zone, tested commit, ccjin exit, receipts commit,
    paths left out) goes in landed.log, on a fail too (receipts null). G4 passes only on ccjin exit 0: exit 2, exit 4 and any other exit fail
    (exit 3). Only integration test files count here (ADR 0086's amendment, Bob, 2026-12-08, creator #26260; SPEC v5.5
    §6 step 2): a test file by `is_test_file` whose path below the zone holds a folder named `integration`, in any case.
    A zone whose scope is the whole repository (`.`, as orc's and runtime's) has no folder below it to read. For such a
    zone, "below the zone" means inside the folders its `owns` lines cover, so it counts the integration test files
    there and no other lane's (land #44229, Orc-Dan #44233; ADR 0193).
    When the zone has no zone-level check id and holds no integration test file, G4 prints
    `zit <zone>: no zone integration tests`, passes and never calls `ccjin run` (no `ccjin status` is asked). A zone that
    holds only unit or validation tests passes this way, since its unit tests run at G1. With an integration test file
    and no zone check it fails with `zit <zone>: FAIL: holds integration test file <first> and selects no zone check;
    the zone needs a zone check for its tests` (G4 row ccjin 8), likewise with no ccjin run or status call. A zone that
    holds integration test files and whose run selects none of them still fails. Without ccjin, G4 has selected
    nothing when it builds no zone-test step or every step record says NO TESTS, and then passes only when the zone
    holds no integration test file. orc's
    ids come from `orchestrator_jin_checks.zone`, its files from `orchestrator_owns`. Could-not-start
    (a folder lacking a root file the repo has or the lane's `jin.toml` the repo has, a check file that cannot be read or parsed, or ccjin not found) prints one
    `could not start` line each and fails with result 127 (exit 3). A run that exits neither 0 nor 1 also prints a `could not start` line naming the exit and fails with that exit code (exit 3).
  - **G4 base comparison.** The base leg runs the failing tests' files in a detached tree at the base commit.
    Before the run, that tree gets the zone's root files that git does not track: the repo's makefile when the tree
    has none, and each `[land] root_files` path the repo has on disk and the tree lacks. A base leg that cannot
    start prints `zit <zone>: base leg could not start: <reason>` and proves no base red; the zone run's own lines
    stay `zit <zone>: could not start: <reason>`. Before adding its tree, the base leg prunes stale worktree
    registrations.
  - **zit records.** A REFUSED record prints its reason; the zit cause reads `zone integration steps refused (a
    tool fault, not a red): <reason>` followed by any real failing ids. A pure refusal writes no `landed.log` row.
  - G6 to G9 are built below; the records gain `g6`, `g8`, `g7_no_checks` and `g7_receipts`, and G7 commits `receipts: G7` with the held G9 set.
  - **G6** records `ccjin proven <squash> --json` per check: kind, level, verdict and receipt id.
  - **G7** runs one step chosen by cover, whatever form the lanes take: with `ccjin --version` 0.4.0 or later, `ccjin run --level integration <the batch's changed files that exist in the integration folder, then the ids, from `ccjin checks --json`, of the integration checks whose covers take in a path the batch deleted or are empty>` (`ccjin run --level integration .` when that answer cannot be read); otherwise `ccjin run --level integration .`. When `ccjin status --level integration <the same selectors> --json` lists no check and no problem, nothing runs, `G7: no integration check covers this batch, nothing runs` is printed, and `g7_no_checks` lists the reached zones (else `[]`; written only when the landing reaches paths). A status answer that cannot be read keeps the step, which then fails. It then makes one receipts-only commit
    on integration before G8, taking any waiting G9 file set with it.
  - **G8** records `ccjin proven <integration> --json` check by check, and publishes whatever it says.
  - **G9** (`ccjin_validate`) on a local tier runs in the tier's clone at the commit `ccjin run --level integration`, then `ccjin run --level validation` (`ccjin_validation_runs`), each path-less, with its own level's `CODETEAM_TEST_GROUP`, and only when `ccjin status --level <level> --json` lists a check or a problem (else that level is recorded as `no checks`, which is not a failure); both levels' status is asked before anything runs. Any run that exits other than 0 makes the result `fail`; a status answer that cannot be read, or ccjin not found, makes it `error` and nothing is held. It holds the run's receipts file set outside the integration folder for the next G7 commit. On a remote tier it runs the tier's own suite and keeps no receipts and no `ccjin` runs.
  - `codeteam-land finding` takes `--receipt ID` or `none`, and the row's `receipt` field exists only on a ccjin team; the findings count counts each kind.
  - At G7 and G9, a level whose `ccjin status` lists no check and no problem runs nothing; the
    record says so, and it is never a failure.
  - The `.test-record` and `zone-test-commits.jsonl` writes and the
    `uncommitted(except_records)` exception do not apply. Every other team works as above.
- **`[land] zit_skip`** (`zit_passes`, `_unowned_roots`) is a list of globs. The ZIT of a zone the manifest does not name (`orc`,
  which tests the unowned test roots) leaves out each unowned root a glob matches, and everything below it (vendored code). It
  leaves out the integration and validation test folders whether or not the key is set; unset, it leaves nothing else out.
- **Finding kinds** gain `convention` (after `comment`, before `other`), for a breach of a code convention.

Tests: unit `tests/unit/land-v55-published_change.py`, `tests/unit/land-v55-record_fixes.py`, `tests/unit/land-v55-close_fixes.py`, `tests/unit/land-v55-ask_review.py`, `tests/unit/land-v55-cmd_squash.py`, `tests/unit/land-v55-publish_landing.py`, `tests/unit/land-v55-change_finding.py`, `tests/unit/land-v55-rekind_finding.py`, `tests/unit/land-v55-change_reviewed.py`, `tests/unit/land-v55-change_layer_changes.py`, `tests/unit/land-v55-manifest_at.py`, `tests/unit/land-v55-cmd_layers.py`, `tests/unit/land-v55-review-commands.py`, `tests/unit/land-v55-findings-characterization.py`, `tests/unit/land-v55-validation-text.py`, `tests/unit/land-v55-drop_fixes.py`, `tests/unit/land-v55-squash-withdraw.py`, `tests/unit/land-v55-zit-slow-tests.py`, `tests/unit/land-v55-slow-fixes.py`, `tests/unit/land-slow-tests-request.py`, `tests/unit/land-v55-landing_list.py`, `tests/unit/land-v55-g7_commands.py`, `tests/unit/land-v55-code_read_docs.py`, `tests/unit/land-v55-doc_fix_crew_docs.py`, `tests/unit/land-v55-doc_fix_crew_refusal.py`, `tests/unit/land-doc-fix-code-read.py`, `tests/unit/land-stage3-doc-fix-refusals.py`, `tests/unit/land-v55-g7_slow_tests.py`, `tests/unit/land-v55-finding_counts.py`, `tests/unit/land-v55-sent_back_records.py`, `tests/unit/land-v55-sent_back_record.py`, `tests/unit/land-v55-sent-back-open.py`, `tests/unit/land-v55-send-back.py`, `tests/unit/land-v55-cmd_findings_count.py`, `tests/unit/land-v55-security_fix_forward.py`, `tests/unit/land-stage3-security.py`, `tests/unit/land-v55-batch_queue.py`, `tests/unit/land-v55-land_batch.py`, `tests/unit/land-v55-landing_members.py`, `tests/unit/land-v55-wait_for_verdict.py`, `tests/unit/land-v55-reset_batch.py`, `tests/unit/land-v55-fail_batch.py`, `tests/unit/land-v55-unowned_failure.py`, `tests/unit/land-v55-publish_batch.py`, `tests/unit/land-v55-batch-commands.py`, `tests/unit/land-v55-function_ranges.py`, `tests/unit/land-v55-failing_test_callees.py`, `tests/unit/land-v55-squash_hunks.py`, `tests/unit/land-v55-record_tool_findings.py`, `tests/unit/land-v55-check_slot_steps.py`, `tests/unit/land-v55-cmd_tool_check.py`, `tests/unit/land-v55-kept_approval.py`, `tests/unit/land-v55-report_moved_zone.py`, `tests/unit/land-v55-keep_moved_approval.py`, `tests/unit/land-v55-check_landing_approval.py`, `tests/unit/land-v55-rerecord_approval.py`, `tests/unit/land-v55-save_approval.py`, `tests/unit/land-v55-save_kept_approval.py`, `tests/unit/land-v55-approval_record.py`, `tests/unit/land-v55-cmd_approve.py`, `tests/unit/land-v55-index_root.py`, `tests/unit/land-v55-append_load_log.py`, `tests/unit/land-v55-changed_since.py`, `tests/unit/land-v55-load_average.py`, `tests/unit/land-v55-load_fix_request.py`, `tests/unit/land-v55-load_history.py`, `tests/unit/land-v55-load_log_rows.py`, `tests/unit/land-v55-rerun_alone.py`, `tests/unit/land-v55-skip_validation.py`, `tests/unit/land-v55-sort_failures.py`, `tests/unit/land-v55-touches_test.py`, `tests/unit/land-v55-unchanged_since_pass.py`, `tests/unit/land-v55-validation-load-loop.py`; integration `zone/tests/integration/test_kinds_zit_validation.py`, `zone/tests/integration/land-v55-close-fixes-leftover.py`, `zone/tests/integration/land-v55-landing.py`, `zone/tests/integration/land-v55-g7-slow-tests.py`, `zone/tests/integration/test_land_v55_g7_code_read_docs.py`, `zone/tests/integration/test_land_v55_findings_count.py`, `zone/tests/integration/test_land_v55_sent_back_rounds.py`, `zone/tests/integration/test_land_v55_cmd_findings_count.py`, `zone/tests/integration/test_land_v55_send_back_history.py`, `zone/tests/integration/test_land_v55_sent_back_open_rounds.py`, `zone/tests/integration/test_land_v55_sent_back_records_rounds.py`, `zone/tests/integration/test_land_stage3_security_fix_forward.py`, `zone/tests/integration/test_land_v55_batch.py`, `zone/tests/integration/test_land_v55_function_ranges_index.py`, `zone/tests/integration/test_land_v55_change_layer_changes.py`, `zone/tests/integration/test_land_v55_tool_findings.py`, `zone/tests/integration/test_land_v55_g7_tool_check.py`, `zone/tests/integration/test_land_v55_tool_cctao_check_run.py`, `zone/tests/integration/test_land_v55_tool_check_key.py`, `zone/tests/integration/test_land_v55_kong_fix_real.py`, `zone/tests/integration/land-v55-keep-moved-approval.py`, `zone/tests/integration/land-v55-approval-keep-composed.py`, `zone/tests/integration/test_land_v55_index_root_fs.py`, `zone/tests/integration/test_land_v55_unowned_failure_callees.py`, `zone/tests/integration/test_land_v55_g7_fix_forward.py`, `zone/tests/integration/test_land_v55_g7_check_folders.py`, `zone/tests/integration/test_land_v55_g7_owner_tie.py`, `zone/tests/integration/land-v55-sets-stage12.py`, `zone/tests/integration/land-v55-sets-g4.py`, `zone/tests/integration/land-v55-sets-g5-origin.py`, `zone/tests/integration/land-v55-sets-landing.py`, `zone/tests/integration/land-v55-sets-skip.py`, `zone/tests/integration/land-v55-publish-recheck.py`.
