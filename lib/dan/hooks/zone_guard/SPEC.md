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
refusals (mode_packages.py). Read-only seats also get the git refusals described below. A lane on a zone (not ".") gets
everything below. A whole-repo lane (zone ".") with other lanes' folders to respect
(a walled lane) may run and build anything; its edits and shell writes are walled, it
gets the git checks (the R-1 scratch-clone refusal, the paths of git add, rm, mv, restore and checkout judged
against its walls, where a checkout with no `--` skips its first word only when it resolves
as a revision (through the git port, from the worktree root) and judges every other word; `.` is judged as the git folder
and `:/` as the worktree root; a folder holding the zone is judged for every subcommand but add, and add exempts it only when the folder is in one of the lane's own copies (zone/docs/SPEC.md), the refusal of a
git command that moves a zone ref: zone_ref_move.py, which also refuses a ref word the shell expands (`$`, a backtick, a leading `~`),
a git subcommand word holding `$` or a backtick, and a non-builtin git subcommand whose alias it cannot read: run
with a git config variable (GIT_CONFIG_COUNT, GIT_CONFIG_PARAMETERS, GIT_CONFIG_KEY_<n>, GIT_CONFIG_VALUE_<n>, GIT_DIR, GIT_COMMON_DIR) holding `$`, a backtick
or `~` in its own VAR= prefix, with a global option word holding `$` or a backtick (a `-c` value only for an alias., include.,
includeIf. or remote. key, or a key holding `$` or a backtick), or with a -C, --git-dir,
--work-tree or `-c core.worktree` value starting with `~`; an alias a git config sets after a cd the guard cannot follow, or with `--file`, `--global` or `--system`, is recorded as applying in every folder, so a differing value in the folder's own config is refused; each prints as its own text, not as "outside zone"),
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
            A lane's walls, for writes (not git add, rm, mv, restore or checkout) and for runs (make, test, build,
            package-manager roots), also take in the paths <team root>/team/guard-allow.toml lists for
            that lane or "*" (never that file or a folder above it), read on each call (guard_allow.py); a write or run
            refusal of a path outside the repository's worktrees, and not one that reaches the list file (never
            that file or a folder above it), ends with how to ask Orc to add one. A write to that file by a lane (not the orchestrator's zone) is
            refused wherever a path the guard reads lies, a hard link included
            (is_allow_file.py), with no such ask.
            On a team whose manifest sets `[land] jin = 2`, an Edit, Write, MultiEdit or
            NotebookEdit under a worktree's validation/jin/ (matched case-folded) is refused to every
            session the pretool hook judges, the package-manager-only sessions below included: only ccjin
            writes there (jin_write.py, mode_packages.py); a Bash ccjin run is not refused.
            An edit, a shell write, or git add, rm, mv, restore or checkout on a path under the manifest's
            top-level workshop_files, or a removal, move source, git rm, mv, restore or checkout of a folder above
            one, is refused to every session but the designer's and the docs seat's, the orchestrator's zone
            included, whatever orchestrator_owns or lane_shared say (workshop_refusal.py, SPEC v5.5 §23). Outside the
            live checkout, a matching path whose enclosing worktrees all belong to other repositories is not treated as
            a workshop file; an unknown repository or a destructive target containing a nested worktree keeps the match.
            So is an edit or write on a
            file whose name starts with SPEC or INTERFACE, in any case unless an underscore follows the prefix, in a
            request folder (its Wuji record's kind "request", any zone), with the error "the docs seat writes SPEC files
            from what landed; put nothing about it in your hand-back; there are no hand-written INTERFACE files"
            (docs_files_refusal.py, SPEC v5.5 §26). The docs seat is the manifest assistant named by CODETEAM_SESSION
            whose agent is "docs" (docs_seat.py). Outside a request folder the docs seat is also
            refused the unreadable or INTERFACE names described in zone/docs/SPEC.md's packages-only paragraph
            (refuse_unplaced_interface.py); the refusal says it cannot resolve the word to a name that is not an
            INTERFACE file. In the
            package-manager-only sessions below the edit tools are judged, and of a Bash call only its removals,
            move sources and git add, rm, mv, restore and checkout, for workshop files. A readable git alias
            that expands to apply or am is also checked for patch writes, including inside a runner.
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
            A lane session's `ccwuji` command is refused with --actor on a verb
            that writes (save, absorb, resolve), and when its verb is neither an agent verb
            (status, save, resolve, absorb) nor a read verb (log, stats, help); for zoned and walled lanes an agent verb is also refused in a folder that is
            not one of the lane's own (check_ccwuji.py).
            `ccwuji land`, `publish` and `publish-hotfix` (without a help flag) are refused in every codeteam
            session but the integrator's own (the manifest assistant whose agent is integration-builder), its
            subagents too (check_ccwuji_landing.py).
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
            The read-only seats also get the git refusals described below.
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
            HEAD, it logs a skip, undoes nothing and does not block.
  stop      Stop. After the handoff ("Ready. Run /compact now."), has codeteam run
            /compact and then the resume line. After a push or a closed request
            with no moot note filed, sends the session back to file it, once. A push
            is a command that runs one (runs_push), not text that names it. A Write,
            Edit or MultiEdit of the lane's ledger/memory/pending-moot.md after the push counts
            as filed (the pair parked while moot does not answer). First of
            all, a lane session starts `ccwuji snapshot` of its Wuji request or attempt folder,
            detached, and never waits for it (ccwuji_snapshot.py).
  start     SessionStart (startup, resume, compact). The zone brief for a lane; for the
            orchestrator and designer after a compaction, the product's charter.
  subagent  SubagentStart. The zone rule for every agent the lane starts.
  subagent-stop
            SubagentStop. For a lane session, starts `ccwuji snapshot` of the subagent's
            Wuji request or attempt folder, detached, as stop does; the folder is the cwd
            of the last record carrying one in agent_transcript_path (the hook's cwd is the
            parent session's). Prints nothing.

Which paths a lane may edit (its zone, `owns`, other lanes' areas, the manifest's
orchestrator_owns, reference docs in docs/reference, docs/_public/reference and
docs/internal/reference, lockfiles) is decided by lane_walls.py, which `codeteam push-up` shares (ruling R-3);
the guard keeps the rest (shell, make, git, worktree housekeeping).

Fails open on its own errors (logged): a bug here must not stop the team. Three kinds of unreadable input refuse the
call instead: a ValueError or RecursionError a check raises on its input (decide.py, mode_packages.py,
unreadable_input.py), a command line tokens() cannot read, on lanes and staff seats (check_command; an unwalled
packages-only lane lets an unreadable line through after judging substitutions and checking protected files; but a
runner's argument that inner_git re-feeds, with no dollar-quote, is cut at a comment-starting `#`: with
a ` ; ` or newline after it, the argument is judged with its comments taken out, and when that rest is unreadable and the argument holds no backslash, no ` ; ` and no `<<`, only the text before its quote that never closes is judged (the rest refused as unreadable otherwise), else, with a backslash, the
whole argument, else, when it is unreadable, the part before the `#`; with no such `#` and no backslash it is data when it is unreadable and
holds no ` ; ` and no newline (a newline is judged as a typed ` ; ` is), which no shell runs any of, and over several lines the lines
before its quote that never closes are judged: judged_part.py), and pretool's stdin JSON nested too deep to parse
(zone_guard/main.py). A command whose substitutions would be judged more than 1024 times is refused too, as too much
to judge in the hook's time (judge_substitutions.py).
Hooks cost no tokens; only the text they add to a context does.
```

### Git, patch input and seats

The read-only seats are identified by the manifest agent `spec-guard`, `docs` or `docs-review`, without a lane worktree. A git config write outside the clone is refused on every seat. On a read-only seat a git command with a config pointer is refused, as is one with an include on the line or in an alias chain. A read-only seat without a worktree also refuses a shell alias it cannot read. On a read-only seat a git command is also refused when it runs a non-builtin subcommand after a folder the guard cannot place (`cd "$X" && git x`, or a relative `env -C`, `sudo -D` or `git -C` folder after such a cd, as in `cd "$X" && env -C . git x`), and when an alias the same line sets with git config differs from the value the folder's own config gives it.

A git command that sets a key making git run a program is refused on a read-only seat and on a zoned or walled lane, as on the upstream-PR route. The keys are the one list in `program_key.py` (`PROGRAM_KEYS`, read through `is_program_key` in `is_program_key.py`), which every route reads; `core.pager`, `pager.<command>`, `man.viewer`, `man.<tool>.cmd`, `man.<tool>.path` and `help.browser` are among them. A key counts when it is set with `-c` or `--config-env` on the line or in an expanded alias (an alias the same line sets with git config counts as an expanded alias, and the joined `-cKEY=VALUE` form counts as `-c`), or by a `GIT_CONFIG_COUNT` with `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>` pair or `GIT_CONFIG_PARAMETERS` set for the command, which count as `-c` does on any command a program-keys seat runs, git or not (make, npm, a script, ccwuji, codeteam-land, a shell running a file, a runner's nested command), because git run under that command inherits them; declaration builtins such as `export` are not judged themselves, and the commands after them are judged with the exported pairs (ADR 0269 and its amendment 1). A `GIT_CONFIG_PARAMETERS` the guard cannot read (holding `$` or a backtick, or not splitting into quoted entries) is refused on such a command too, naming the variable. Aliases in the clone's own config are expanded and judged. `set -a` (or `set -o allexport`) makes each bare `NAME=value` after it an exported pair until `set +a` (or `set +o allexport`); on a read-only seat or a lane this includes a runner's argument that runs a script file (`frob 'PAIRS sh script.sh'`), and the refusal names the shell. Run inside `eval` text it holds for the commands after the eval (text holding `$` or a backtick counts as setting it); an unset inside a nested line is not carried out.

A zoned or walled lane's git command with a config pointer (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`, `GIT_CONFIG` or `XDG_CONFIG_HOME` set for the command) or an `include.` or `includeIf.` config on the line or in an expanded alias is refused, including for a builtin. The refusal names the source. On such a lane a `HOME` statement or export is a config pointer too, and refused. Elsewhere a HOME set on the line is resolved, not refused (ADR 0288 and its amendment 2): an unquoted leading `~` in a `git -C` folder is judged at every HOME the line can give (the HOME a separate statement set, else the session's; the session's; and the HOME a command or its runner prefix sets), and git's aliases are read at the line's HOME and at the session's, two different answers being refused. A line that sets HOME to two different values, or to one holding `$`, a backtick or `~`, is refused. The guard reads aliases through git config, including its includes, when the command is not reading stdin; an alias reaching apply is judged as apply. Includes on the line or in an alias affect which `-c alias.*` values can be trusted. With no stdin, an alias the guard cannot read because its `--config-env` or `GIT_CONFIG_*` setting is not set on the command, or holds a value the guard cannot read, is refused on every session subject to diff inspection, as it is with stdin; the refusal names the setting. The refusal of an alias the guard cannot read or follow names `git apply FILE` or `git am FILE` only when a patch is fed on stdin; otherwise it says to run the commands the alias stands for by name. A git command in an argument that a shell parses again counts as having the pointer set when the argument holds a `$` or a backtick the outer shell leaves to that shell: an escaped or single-quoted `$( )` or backtick span counts, also inside a substitution the outer shell runs; a span the outer shell runs does not. Commands in a span the runner's shell runs are judged with the exports made earlier in the same runner text. A span the outer shell runs is judged with the exports of its own line only. A runner that runs its text in the current shell (emulate, eval, sched, trap) keeps the exports that text makes for the segments after it.

`git am` is judged as a patch reader like `git apply`, including in a command substitution; its session commands such as `--continue`, `--skip`, `--abort`, `--quit`, `--resolved`, `--retry`, `--show-current-patch`, `--allow-empty` and `--help` do not read a new patch. A patch the guard cannot read is refused on the sessions subject to diff inspection, except the designer. A patch naming a workshop file is refused, including a nested `git apply`. `git am` places patch paths and `--directory` from the repository top; `git apply` places them from its current folder. An apply refusal caused by reading the patch is printed on the git route as its own reason, not as an outside-zone refusal. Git apply is judged under each reading of its words; diff names beginning with `~` are literal paths beginning `./~`.

### Shell words and runners

In a command prefix, `NAME+=value` appends to a previously recorded value for `NAME`; a later plain `NAME=value` replaces it.

On a lane seat, a setter or declaration whose variable name is still built when the line runs is refused, naming the word, because the guard cannot tell which variable it sets (lane-runtime-built-names; ADR 0291). This covers read, mapfile, printf -v, getopts, wait -p, for, select, let, set -A, zparseopts, coproc, arithmetic targets and the declaration builtins. Built means the name holds `$` or a backtick, or any of `* ? [ ^ ~ # @ !`, or is a setter word ending in `+`. A `name[subscript]` keeps its bracket only where bash does not glob it: a declaration assignment (`declare arr[0]=q`) and arithmetic, `${name[i]:=}` and coproc targets. The PS4 refusal comes first. Staff seats, the orchestrator's zone session and unwalled lanes are not covered.

For a write, a leading tilde the shell may leave literal (including a quoted or escaped tilde, one in `env -S`, a glob's start or an attached option value) is judged both as HOME and as `./~`; an unquoted leading tilde is judged as HOME. A quoted tilde pattern whose literal reading matches nothing is refused. A quoted tilde used as a folder by `cd`, `pushd`, `env -C`, `sudo -D` or `git -C` leaves the folder unknown; `~+`, `~-` and `~N` do too. After a folder the guard cannot follow, a relative `cd`, `pushd`, `env -C`, `sudo -D` or `git -C` folder is unknown too, while an unquoted leading tilde there is HOME. A lane is refused an unknown folder. On other seats, a quoted tilde `git -C` folder is judged for writes both at HOME and as `./~`. On Kong, docs and docs-review a non-builtin subcommand after a folder the guard cannot place is refused; a builtin is judged as before. An attached `env -C` or `sudo -D` tilde value is read as `./~`. In a lane, git add, rm, mv, restore and checkout whose git folder is unknown are refused for each relative pathspec, a quoted-tilde one included, and checkout makes no revision lookup there.

rsync's write options are `--backup-dir`, `--log-file`, `--partial-dir`, `--temp-dir` and `-T` (alone, or in a short cluster before any of `B e f M @`), `--write-batch` and `--only-write-batch`, each as `=VALUE` or the next word, and each also by any unambiguous prefix. A value glued to `-T` is judged as written and without a leading `=`. A batch option also writes `VALUE.sh`.

The guard judges the command line run by `parallel`, Docker and Podman `exec` and `run`, and kubectl `exec` and `run`, after their options, subcommand and target. A nested runner or shell is judged in turn. Words following an interpreter's script operand are data; after a non-runner program under Docker, Podman or kubectl, its arguments are data. A shell-rewritten word before the program, including in an outer runner, can make later words possible program positions, including quoted container or option-value words; an unknown option can also make later words possible program positions. Podman `exec` or `run` `--latest`, bare or with a true value (`=true`, `=1`, `=t` and the other Go ParseBool trues), and `podman exec`'s `-l`, alone or in a short-option cluster, take the place of the container word; `--latest=false` does not, so the word after it is the container. With stdin fed, arguments of an unknown runner are also considered as possible stdin shells. `xargs` normally gives its child `/dev/null` as stdin; `-o`, `--open-tty`, `-a`, `--arg-file` and unknown options can change that.

The restricted shells rbash, rzsh, rksh, yash, posh, oksh, loksh, pdksh and lksh are judged as shells, including when reading stdin. Shell `-c` text, `su -c`, `sudo` or `doas -s`, `flock` and `script -c`, and `watch` without `-x` are read as shell text. `emulate ... -c` text is read like eval's (text holding `$` is unknown config on read-only seats). Python `-c` and Node `-e` program text is not read as shell words, although substitutions are judged. The message of `codeteam say`, `codeteam2 say` and `ccdan say` is data only when the shell leaves each `$` and backtick in it as text (in single quotes or after a backslash). A message holding an active expansion (`$(...)`, a backtick, `$VAR` or `${...}`, unquoted or in double quotes) is judged whole. The message is the words after the five positionals (manifest, channel, sender, type, to). `--`, and for codeteam2 `--no-wake` or any abbreviation of it, are not counted. The program, flags, positionals, other subcommands and every other program are judged as before, and substitutions and commands after shell separators are still judged. A relative worktree file may be sourced on a line with git unless the line also sets a guarded config pointer, config environment entry or include; a source found through PATH or read from stdin is refused.

SSH `-F`, `-o Include` and the `-o` options `LocalCommand`, `ProxyCommand`, `KnownHostsCommand` and `Match exec` are refused, including through runners and without stdin. SSH's user config is scanned when stdin is fed. A `core.sshCommand` set on a git line is judged as the command line git runs: given with `-c` or `--config-env`, to a `git clone` as its `-c` or `--config` or as a bundled short `-c` (`-qc KEY=VALUE`), in an alias expansion's `-c`, in each git command a `!` alias body runs, or in the environment (`GIT_CONFIG_COUNT` with `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>`, `GIT_CONFIG_PARAMETERS`, `GIT_SSH_COMMAND`, and `GIT_SSH`, which git runs as one program word). A value the guard cannot read, from `--config-env` or the environment, is refused. A `GIT_CONFIG_PARAMETERS` that holds `$` or a backtick, or does not split into quoted entries, is refused on every git line the guard judges, whatever keys it holds, and on any command a program-keys seat runs; the refusal names the variable.

### Test and package routes

The guard reads hand-step records from `<team root>/team/hand-steps`. The root comes from the manifest's `worktree_root`, or from `~/devlop/team-<manifest stem>` when the manifest names a product and has no `worktree_root`; a manifest naming neither has no hand-step folder.

An unknown launcher option for npx, mise, uv, poetry, pipenv or pdm is refused when the guard cannot tell what it runs. A lane's `cargo publish` is refused directly or through a cargo alias; `--dry-run` is allowed. Aliases are read from command `--config` entries, `CARGO_ALIAS_*`, then `.cargo/config` or `.cargo/config.toml` from the working folder upward and `$CARGO_HOME`, following at most 16 expansions. When no configured alias of that name is found, cargo's own short names `t`, `b`, `r`, `c`, `d` and `rm` resolve to test, build, run, check, doc and remove; a builtin subcommand name is never an alias.

Coder and test-writer subagents are refused `make test-one`, `test-one-no-features`, `test-repeat`, `zone-test-one`, `zone-test` and `zone-check`: the test-runner runs them. A test-runner may run `make zone-test`; other subagents may not. A lane may run `make clean`, `make zone-clean` or `make tingclean`, plain or with `-C <folder>`, only when make's folder is inside one of its own request folders (`wo/<lane>/<request>`, live or finished) or its zone folder (`zwt/<lane>`). Anywhere else (another lane's folders, the lane's standing copy and its zone subfolders, a folder on the guard's allow list) it is refused with a reason, and always with `CLEAN_DIRS` set. Makefiles named by `-f`, `--file` or `--makefile` are resolved from the folder after make's `-C` options; their folders are checked for runs, and the own-Makefile target exemption requires every named Makefile to be in the lane's zone.

`CLEAN_DIRS`, `ZONE_TEST`, `ZONE_ROOT` and `ZONE_TOOL` count as set when set on the line, through env, in `MAKEFLAGS` or `GNUMAKEFLAGS`, or in any `-E` or `--eval` form, with any assignment operator, `export`, `override` or `define`. Clustered short options and shortened long options are read, and `--` ends options. `make -n` and `make -q` are judged like any other make call. The make check refuses a variable name holding `$`, `\`, `(`, `)`, `{` or `}` (make expands or joins it). `DIR` and `ZONE` set in `-E`/`--eval`, `MAKEFLAGS` or `GNUMAKEFLAGS` text are judged by the `DIR` and `ZONE` checks, every value the call sets is judged, and a `DIR` or `ZONE` set by `define` is refused. A value in `MAKEFLAGS` text ends at a blank; one in eval text ends at `#` or a newline. A `DIR` holding `$`, in eval or flags text, is not checked, as on the command line. For `zone-check`, `DIR` counts as given when an eval's first line, a separate `-E` word's first line, or a word of a `MAKEFLAGS` or `GNUMAKEFLAGS` value assigns it. A target holding `$` is refused outside the in-zone exemption, since make expands it and the guard cannot tell which target runs.

### Limits

The guard does not read script file contents, including a file written earlier and then sourced. A source without git on its line is not judged; sourced paths are not resolved against a `cd` on the line. On the other seats, a builtin made to run a command by a `-c` configuration key is not refused. A lane's shell alias written to a config file and then run is not refused. Docker compose exec, kubectl debug and exec `-f`, and some nested or unknown runners are not fully read; `parallel` can over-refuse a shell word fed on stdin. `git hash-object --stdin` and `git update-index --stdin` are not judged, and `git am` mail bodies are read raw. On packages-only seats a substitution the guard cannot read can pass with the rest of the line; package-manager commands inside a case span can pass unjudged. When a runner supplies the value of a trailing git `-c` or `--config-env`, that config is not seen; similarly, runner-supplied values of trailing `-C`, `--git-dir`, `--work-tree`, `--namespace` or `--attr-source` do not reveal the folder. A leading `-C` inside an `env -S` string is not read as env's folder option. On Kong, a git line whose whole tail is fed from stdin (`printf '-C /x apply x.diff' | xargs git`) is not judged; it is a documented limit with the #80/#82 runner limits, and no new control is added until it recurs.

If the hook cannot import `dan`, it attempts to log `result=error_fail_open` to `$HOME/.claude/audit/hook-events.log` and exits successfully without output. With HOME unset it uses the user's home; with HOME empty it logs nothing.

