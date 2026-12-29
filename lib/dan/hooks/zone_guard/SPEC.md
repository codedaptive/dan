## SPEC

The shared wall rule now lives in `dan.paths.walls`. The guard reads ownership through `dan.hooks.zone_guard.ownership`. The original entry specification follows.

```text
codeteam zone guard (2026-10-23, the user's ruling): a lane session, and every
agent it starts, works in its own zone and nowhere else. The whole repo is in the
lane's worktree only so its zone can build; nothing outside the zone is the lane's
to edit, build alone, test or run, except the paths <team root>/team/guard-allow.toml
lists for that lane or "*" (see pretool below).

Acts for a lane session (CODETEAM_SWT and CODETEAM_SESSION set), and in pretool for the
orchestrator's session (ORC_ZONE: CODETEAM_SESSION "orc", a manifest, no CODETEAM_SWT; D587:
the orchestrator holds no code package and runs no coders). The orchestrator's writes (edits,
shell writes, git rm, mv, restore, checkout, clean, reset --hard/--merge/--keep, stash
push/save/pop/apply/branch) inside a code package folder, or on a folder holding one, are
refused with the lane that should own it (orc_package_refusal.py, orc_git_refusal.py), so a
bare `git stash` in a tree holding a package is refused; its git merge, its other git
commands, make, test and build commands are not checked, and the manifest's
orchestrator_owns is never read for it. The orchestrator is also refused a package manager
(pnpm, npm, yarn, npx, bun, corepack and their runners) as every session is (pretool below), its
walls being a git worktree under ~/devlop or ~/dev_docs (check_package_manager.py). The check refuses
what it recognises; its accepted
limits (`cd $VAR`, the words xargs reads from stdin, find's `{}` and similar forms it cannot resolve, interpreter writes (awk among them), git aliases, exclude pathspecs, git
merge, git add, a branch switch by git switch or checkout <branch>) are listed in orc_package_refusal.py. Sessions codeteam did not start pass straight through. Orchestrator, designer and guard sessions
get the context, stop and start hooks (staff_session; start shows the orchestrator and designer the
product's charter after a compaction); the designer and guard sessions get, in pretool, the
package-manager and du/df checks and the landing-verb, test-runner, ccjin receipt, workshop-file and request-folder SPEC/INTERFACE
refusals alone (mode_packages.py). A lane on a zone (not ".") gets
everything below. A whole-repo lane (zone ".") with other lanes' folders to respect
(a walled lane) may run and build anything; its edits and shell writes are walled, it
gets the git checks (the R-1 scratch-clone refusal, the paths of git add, rm and mv, the refusal of a
git command that moves a zone ref: zone_ref_move.py, which also refuses a ref word the shell expands (`$`, a backtick, a leading `~`),
a git subcommand word holding `$` or a backtick, and a non-builtin git subcommand whose alias it cannot read: run
with a git config variable (GIT_CONFIG*, HOME, XDG_CONFIG_HOME, GIT_DIR, GIT_COMMON_DIR) holding `$`, a backtick
or `~` in its own VAR= prefix, with a global option word holding `$` or a backtick (a `-c` value only for an alias., include.,
includeIf. or remote. key, or a key holding `$` or a backtick), or with a -C, --git-dir,
--work-tree or `-c core.worktree` value starting with `~`; each prints as its own text, not as "outside zone"),
the compaction and note hooks and the subagent rule. A whole-repo lane with no walls
gets the compaction and note hooks, and its writes (edits and shell writes) in its own
worktrees to the paths the team manifest's orchestrator_owns names are refused (a generated file its request may carry aside, as in pretool below), as are
git add, rm and mv on them; its git commands that move a zone ref are refused (zone_ref_move.py) and git apply's
patch targets are judged as writes (check_git_apply.py), no other git check (git restore, commit and the rest are
not checked), no make, test or build check, no subagent
rule. A whole-repo lane with no walls on a manifest with no orchestrator_owns gets, in pretool, the package-manager
and du/df checks and the landing-verb, test-runner, ccjin receipt, workshop-file and request-folder SPEC/INTERFACE refusals alone:
no git refusal. One script, one mode per hook
event (argv[1]):

  pretool   PreToolUse on Edit|Write|MultiEdit|NotebookEdit|Bash. Refuses an edit,
            a shell write, a make target, a test or a build outside the zone
            (exit 2; the reason goes back to the agent); an edit or shell write (including shell rm, unlink
            and mv) of a generated file whose input the v5.5 request already changes is let through
            (generated_write.py, SPEC v5.5 §18); git add, rm and mv of it stay refused.
            Every call it judges (the package-manager-only sessions below too), refused or not, first writes
            <team root>/land/wo/<request>.lead for the request folder the call works in, when the session has a team
            root (CODETEAM_SWT set), a lane (CODETEAM_SESSION set) and land/wo exists: the record is for
            land's finish_ended_folders to tell a live lead's folder from an idle one (lead_beat.py).
            This matcher leaves Read and Grep out, so a stretch of those alone does not beat; widening it is
            a settings change, creator's.
            A lane's walls, for writes (not git add, rm or mv) and for runs (make, test, build,
            package-manager roots), also take in the paths <team root>/team/guard-allow.toml lists for
            that lane or "*" (never that file or a folder above it), read on each call (guard_allow.py); a write or run
            refusal of a path outside the repository's worktrees, and not one that reaches the list file (never
            that file or a folder above it), ends with how to ask Orc to add one. A write to that file by a lane (not the orchestrator's zone) is
            refused wherever a path the guard reads lies, a hard link included
            (is_allow_file.py), with no such ask.
            On a ccjin team, an Edit, Write, MultiEdit or NotebookEdit under a worktree's
            validation/jin/ (matched case-folded) is refused to every
            session the pretool hook judges, the package-manager-only sessions below included: only ccjin
            writes there (jin_write.py, mode_packages.py); a Bash ccjin run is not refused. An integer
            [land] jin selects ccjin only when it is 2; without an integer, a list or tuple [land] root_files
            containing jin.toml selects it.
            An edit, a shell write, or git add, rm, mv, restore or checkout on a path under the manifest's
            top-level workshop_files, or a removal, move source, git rm, mv, restore or checkout of a folder above
            one, is refused to every session but the designer's and the docs seat's, the orchestrator's zone
            included, whatever orchestrator_owns or lane_shared say (workshop_refusal.py, SPEC v5.5 §23); so is one on a
            file whose name starts with SPEC or INTERFACE in a request folder (its Wuji record's kind "request", any
            zone), with an error that names the docs seat (docs_files_refusal.py, SPEC v5.5 §26). The docs seat is
            the manifest assistant named by CODETEAM_SESSION whose agent is "docs" (docs_seat.py). In the
            package-manager-only sessions below the edit tools are judged, and of a Bash call only its removals,
            move sources and git add, rm, mv, restore and checkout, for workshop files.
            A walled lane is not
            refused the make or build, nor a test through make zone-test-one or ccjin (every lane session is refused a direct test runner: tests_via_jin_refusal.py); for an unwalled whole-repo lane a
            write to an orchestrator_owns path is refused (an edit, a shell write, git
            add, rm or mv; an edit or shell write of a generated file as above is let through), and a package manager as below; its other git commands
            are refused when they move a zone ref (zone_ref_move.py), and git apply's
            patch targets are judged as writes (check_git_apply.py); an unwalled lane without
            orchestrator_owns gets the package-manager and du/df checks, the refusal of ccwuji's
            landing verbs (below) and the test-runner, ccjin receipt, workshop-file and request-folder SPEC/INTERFACE
            refusals alone. Every lane
            session that reaches these checks is refused a command word the shell
            rewrites (check_command_word.py).
            On a Jin team a live hand-step record can lift the direct-runner refusal.
            The record is <team folder>/team/hand-steps/<name>.toml. The hooks' team folder
            is the manifest's worktree_root with ~ expanded, or ~/devlop/team-<stem> when
            absent, empty, blank or not a string, where stem is the symlink-resolved manifest's
            filename without its extension. A relative root is resolved against the symlink-resolved
            manifest's directory; a root that cannot be resolved supplies no team folder. The
            orchestrator's package guard still guards the repository checkout. The record has string
            folder, tool, reason and by fields and timezone-aware written and expires
            datetimes; it is live when written <= now < expires and its interval is at
            most four hours. The working folder and resolved run words, including the
            program but not command-prefix environment values, must lie inside the record
            folder. The check reads brace expansions, $HOME and CODETEAM_* expansions,
            attached short-option values including leading punctuation, --option=value
            and pieces after comma, equals or colon. An earlier export segment does not
            reach this check, and a non-option word such as @/outside/args resolves
            relative to the working folder rather than as /outside/args. A word it
            cannot expand or one with a backtick cannot lift the refusal. An unreadable
            parallel command is never lifted, nor may a subagent use the lift to run
            make zone-test. Only the orchestrator seat may write these records.
            Independently of that lift, the guard judges write destinations in inline
            assignments and carried exports against the walls: TMPDIR, HOME,
            CARGO_TARGET_DIR, CARGO_BUILD_TARGET_DIR, CARGO_HOME, GOCACHE, GOMODCACHE,
            GOPATH (its first entry), PYTHONPYCACHEPREFIX, COVERAGE_FILE, XDG_CACHE_HOME,
            UV_CACHE_DIR, PIP_CACHE_DIR and ZONE_ROOT. It expands known values from the line and
            session, including PWD at the export's folder; an unknown value remains as
            written for the write check. It considers both left-to-right prefix assignment
            and expansion from the prior environment. Exports, declare -x, typeset -x
            and bare assignments carry to later segments; alternative readings include
            no carried exports and prior rebindings. More than 16 readings is refused
            with the re-bound variable named and a direction to split the line.
            For make, ZONE_ROOT is judged as a write location in prefixes and on its
            command line, including under -e or MAKEFLAGS=e; relative values are read
            from make's folder after -C. An unresolved make folder is refused. In a lane session an empty ZONE_ROOT, from a
            make command's prefix, its environment (make -e or MAKEFLAGS=e) or its command
            line, is refused. A DIR holding a command substitution is refused unless it is a
            plain `mktemp -d`, judged as the folder it makes; under parallel the same holds
            when the substitution is one word of the make line. A DIR variable the guard can
            resolve is judged as its value; one it cannot resolve is left to make.
            Make-syntax `$(NAME)` in DIR is refused in a lane, because the guard's words
            carry no quotes. ZONE_TOOL
            environment prefixes pass; ZONE_TEST is judged as a command from make's
            folder, and a ZONE prefix naming another zone is refused unless overridden
            by a command-line ZONE. Make command-line ZONE_TEST and ZONE_TOOL overrides
            remain refused. Git builtins
            in a scratch repository are not looked up as aliases; commit and push there
            remain refused.
            Every codeteam session and its subagents, lane or staff, are refused `ccwuji --actor`
            (or `--actor=`) on a verb that writes: save, absorb and resolve. The one exception is
            `resolve` in a folder whose Wuji record is of kind zone (ccwuji_actor_refused.py, from
            check_ccwuji_landing.py). Every session and its subagents are also refused a raw verb
            that moves a branch, a folder or a record, with a line naming `codeteam-land`. A verb counts
            as moving when it is neither an agent verb (status, save, resolve, absorb) nor a staff
            read (log, stats, help, overlap, disk, `guard status`, `evidence list`); any unknown
            option before the verb is refused too. For a lane session with walls (lane_session.py:
            walls and a lane both set), check_ccwuji.py also refuses any verb that is neither an agent verb (status,
            save, resolve, absorb) nor a lane read (log, stats, help), and refuses an agent verb in
            a folder that is not one of the lane's own.
            `land`, `publish` and `publish-hotfix` pass only in the integrator's own session (the
            manifest assistant whose agent is integration-builder), not its subagents. Help is read
            as Wuji reads it: `--help` or `-h` anywhere before `--`, including where a `--key` or
            `--actor` value would stand; `--version` only when it is the whole line after the known
            globals (check_ccwuji_landing.py, ccwuji_help.py, ccwuji_words.py).
            A write in a folder whose Wuji record is there but cannot be read, or lacks a valid
            kind or a string zone, is refused to every session, naming the file and saying the
            folder must be cut again (wuji_record_refusal.py, via staff_refusal). A lane's Bash
            call in such a folder is refused, reads included (shell_writes_record.py). The
            shared folder record reader also refuses invalid path lists or base and deeply
            nested JSON; its reason is named in the refusal.
            In a lane session, inner-git reading leaves the message body of `codeteam say`
            and `codeteam2 say` unjudged: it begins at the seventh argument after every
            `--no-wake` is dropped. The manifest, channel, sender, type and recipient are
            judged like other unlisted runner arguments. Command substitutions and backtick
            expansions anywhere on the line, including the body, are still judged. Two
            consecutive shell-rewritten words before the body may be refused as a possible
            git command and subcommand.
            Every session codeteam starts is refused a package manager (pnpm, npm,
            yarn, npx, bun, corepack and their runners) whose project root (the
            nearest package.json or pnpm-workspace.yaml walking up from the working
            folder or its --dir, -C, --prefix or --cwd; and the one found from a
            npm_config_prefix in front of it) is outside its walls (a session with no lane worktree:
            not in a git worktree under ~/devlop or ~/dev_docs), is not found, or
            cannot be known; one with a workspace file above that root (a
            pnpm-workspace.yaml, or a package.json with "workspaces") outside its
            walls; one whose --workspace, npm's -w, --filter or -F names a folder outside
            them; `corepack enable` without an --install-directory inside them; and
            a global install (-g, --global (any value but false), short flags run
            together carrying g, --location global, npm_config_global or
            npm_config_location=global in front of it, or yarn's `global`
            subcommand) (check_package_manager.py). Every session codeteam starts is also
            refused du and df, through the wrappers the guard strips (strip_prefix.py, strip_keywords.py: env, sudo,
            doas, nice, time,
            timeout, nohup, command, caffeinate, exec and the like; the commands xargs, find -exec, arch, flock,
            watch, ionice, taskset, the shells (bash, sh, zsh, dash, fish, su -c...), setsid, script, chrt, numactl, strace, ltrace,
            xcrun and sandbox-exec run; a full path; eval) (check_disk_space.py).
            The designer and guard
            sessions and an unwalled whole-repo lane without orchestrator_owns get
            these two checks and the landing-verb refusal alone, on Bash commands, and the ccjin receipt, workshop-file
            and request-folder SPEC/INTERFACE refusals above, on the edit tools (mode_packages.py).
            For the orchestrator, besides that and the workshop-file and request-folder SPEC/INTERFACE refusals, only
            an edit, a shell write or a git command that
            writes the worktree in a code package folder, or on a folder holding
            one, is refused (D587, orc_git_refusal.py). git rm, mv, restore, checkout and stash push
            judge each pathspec by the path it names (orc_pathspec.py: `.`, `:/`,
            `:(top)`, `:(glob)`, `:(literal)`; exclude pathspecs and `-A` are
            skipped); clean, reset --hard/--merge/--keep, stash pop/apply/branch
            and a stash push or save with no pathspec judge the repository top
            they run in, so a bare `git stash` in a tree holding a package is
            refused. rm, mv, restore (not --staged alone), checkout and stash push
            with --pathspec-from-file also judge that top. git merge and add (but for a
            workshop file or a request-folder SPEC or INTERFACE file) are not judged (S-43).
  context   PostToolUse. At 70% of the context window, tells the session to finish
            its step and end its turn. On herdr the loop sends /compact at the
            next turn end even with background leads, then the resume line.
            Mail waits until the resume turn ends. The warning itself is never
            posted as an inbox message. For a request lead's call whose cwd or
            paths lie in one of its lane's request folders
            (<team>/wo/<lane>/<request>), shows land's
            <team>/land/wo/<request>.hotfix-notice once and renames it
            <request>.hotfix-notice.shown. For a walled lane and its subagents,
            after each Bash call in its Wuji request folder it checks the paths
            the call changed there (recorded by pretool) and blocks, naming each
            path outside the walls: a new file is quarantined and removed, a
            tracked file's patch is quarantined and the file restored to the
            request's base; a folder, a special file, a path changed before the
            call or one git cannot restore is left. When the call changed the
            request base or moved HEAD to a commit not holding the recorded
            HEAD, it logs a skip, undoes nothing and does not block. After the
            call it reads the folder's Wuji record again: an unreadable or
            invalid record blocks with the fault, without judging or undoing
            changes. If the record no longer names a request folder of this
            lane, the call is not checked and the skip is logged.
  stop      Stop. After the handoff ("Ready. Run /compact now."), has codeteam run
            /compact and then the resume line. After a push or a closed request
            with no moot note filed, sends the session back to file it, once. A push
            is a command that runs one (runs_push), not text that names it. A Write,
            Edit or MultiEdit of the lane's ledger/memory/pending-moot.md after the push counts
            as filed (the pair parked while moot does not answer). First of
            all, a lane session starts `ccwuji snapshot` of its Wuji request or attempt folder,
            detached, and never waits for it (ccwuji_snapshot.py). A folder whose `wuji-folder.json` is there
            but cannot be read gets no snapshot and one `ccwuji_snapshot_fault` line in the
            hook log.
  start     SessionStart (startup, resume, compact). The zone brief, including the handoff
            line, is also shown for a whole-repo lane. An unwalled whole-repo lane's
            brief names the test route selected by proving_route and the main refusals;
            its fence and subagent rule remain off. For the orchestrator and designer
            after a compaction, show the product's charter. On Codex SessionStart, the thread
            recorder writes the supplied session ID, Codex harness, source and optional transcript
            path to the seat's .thread.json. A missing session ID is logged without writing a record;
            a missing CODETEAM_SESSION is reported on stderr without blocking startup.
  subagent  SubagentStart. The zone rule for every agent the lane starts.
  subagent-stop
            SubagentStop. For a lane session, starts `ccwuji snapshot` of the subagent's
            Wuji request or attempt folder, detached, as stop does; the folder is the cwd
            of the last record carrying one in agent_transcript_path (the hook's cwd is the
            parent session's). Prints nothing.

The memory guard checks handoff files, other teams' ledgers, MOOT tool calls and editor
Reads against seat memory access. An old `<home>/ledger/reports/handoff.md`, or any file in
`<home>/ledger/reports` whose name starts with `handoff.md` (such as `handoff.md.aside` or
`handoff.md.bak`), is the caller's own when its home is the resolved parent of `CLAUDE_CODE_TMPDIR`. Another
home belongs to a seat only when the team session named by the home folder has a
matching resolved home; otherwise access is refused. The same own/team handoff table
applies, with that seat as target: a team-role seat may read another seat's handoff,
including an external assistant's old handoff, but may not write it. Subagents are narrowed by their agent type; a missing type or a
raising access check refuses. Editor Read is checked; Grep is not. Shell read checks
include redirects and option values, and refuse unresolved ledger words and patterns
past the glob cap.

MOOT names prefixed `mcp__moot_repo__` or `mcp__plugin_mootx01_memory__` use repo
scope; `mcp__moot_central__` uses central scope. Recognized repo read tools ask for
read; other repo tools and all central tools ask for read-write. Other MCP names pass.
The start brief shows its questions line only when repo questions read is allowed.
Hooks resolve the seat through `dan.ports.team_session_key`; the local team port uses
`dan.team.team_hook.team_hook(files, manifest)`.

The guard checks new files against the worktree's `layout.toml` before an editor
creates them and after Bash, when new-against-base files outside the layout are
quarantined and removed. Existing, base and ignored paths are skipped; a path outside
both walls and layout gets the walls sentence. Tracked files are not restored for
layout. Only the designer may write `layout.toml`, even when it does not yet exist;
unresolved Bash words are refused to other seats when a layout exists. With no layout
there is no layout check; invalid or unreadable layout and errors checking base or
ignore rules fail open and are logged.

The zone and harness guards resolve judged paths as the kernel walks them, following
a symlinked folder before a later `..`. A plain `rm` or `unlink` instead judges its
final component without following it, resolving its parent as the kernel walks it. A link inside the walls may therefore be removed
regardless of its target, except links to the guard allow-list file. Recursive removal,
a trailing slash, a final `.` or `..`, other writes and packages-only checks retain
their target-following judgment.

Which paths a lane may edit (its zone, `owns`, other lanes' areas, the manifest's
orchestrator_owns, reference docs in docs/reference, docs/_public/reference and
docs/internal/reference, lockfiles) is decided by lane_walls.py, which `codeteam push-up` shares (ruling R-3);
the guard keeps the rest (shell, make, git, worktree housekeeping).

Fails open on its own errors (logged): a bug here must not stop the team. Three kinds of unreadable input refuse the
call instead: a ValueError or RecursionError a check raises on its input (decide.py, mode_packages.py,
unreadable_input.py), a command line tokens() cannot read, outside packages-only sessions (check_command; but a
runner's argument that inner_git re-feeds, with no dollar-quote, is cut at a comment-starting `#`: with
a ` ; ` or newline after it, the whole argument is judged with its comments taken out, else, with a backslash, the
whole argument, else, when it is unreadable, the part before the `#`; with no such `#` and no backslash it is data when it is unreadable and
holds no ` ; ` (no newline; a typed ` ; ` is judged too), which no shell runs any of, and over several lines the lines
before its quote that never closes are judged: judged_part.py), and pretool's stdin JSON nested too deep to parse
(zone_guard/main.py). A command whose substitutions would be judged more than 1024 times is refused too, as too much
to judge in the hook's time (judge_substitutions.py).
An escaped \$ in a cd, pushd, env -C or sudo -D folder is read as a literal dollar;
forms whose tokenization loses the escape or quotes can still be refused. A sed script
word without the letter e is data; a script containing e is judged as a possible command.
Assignments in nested shells are read at any depth, subject to the reader limits above.
A VAR= prefix passed to an inner folder or line (env -C, env -S, sudo -D, shell -c,
a runner or eval) is expanded in the outer folder. A write variable set to a recognized
standalone $(mktemp -d) is judged as a new folder in the current TMPDIR; an explicit
path template is judged by its path. Some nested and appended forms are not recognized.
Each prefix value on a parallel line is judged; a placeholder in one can be unknown.
A parallel line in which make or gmake is the program of any of its commands, a `cd`
or a shell `-c` line included, gets make's full checks, with the parallel command's own
VAR= prefix (ZONE_TEST) handed to them; other lines keep package checks and no prefix
is handed.
Hooks cost no tokens; only the text they add to a context does.
```

## The Director seat

When the team manifest cannot be read or parsed, a staff session other than the
orchestrator keeps only Read, Glob, Grep, TaskCreate, TaskUpdate, TaskList and
TaskGet. Other tools are refused with a line naming the manifest and creator;
lane sessions and the orchestrator are exempt from this manifest-fault refusal
(SPEC v5.5 §8).

A session whose `CODETEAM_SESSION` names an `[[assistants]]` entry with `agent = "director"` is read-only (herdr-core §14). The guard allows Read, Glob, Grep, ToolSearch, the task list (TaskCreate, TaskUpdate, TaskList, TaskGet) and Ting. It also allows the specified MOOT reads, memory filing, journal and fact tools, subject to the memory check except as stated below.

Bash is allowed only for:

- `codeteam2 status`;
- `codeteam-question`;
- `codeteam2 say` on the Director's own team's manifest and under its own name, to the orchestrator, designer, a user, creator or codeteam, never to `all`, on a `link:` channel or on an external assistant's channel;
- `codeteam2 say <manifest> reports <Director> REPORT <name>.md <text>`, where `<name>.md` is a bare file name.

`--no-wake` is dropped before the words are read. A line with a redirect, a `VAR=` prefix, `$`, a backtick, a heredoc or a process substitution is refused. Edit, Write, MultiEdit, NotebookEdit, Agent, Task and other tools outside the allowlist are refused with `a Director seat is read-only`. Only the Director's `moot_file_memory` skips the memory-policy check; journal, fact and read calls pass it like any seat's.

