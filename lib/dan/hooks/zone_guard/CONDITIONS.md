- Pretool, context, start, stop and subagent verdicts preserve the recorded status and both output streams — zone/tests/test_zone_guard_decisions.py::test_zone_decision
- CLI and pretool agree on owners, whole-repository lanes, lockfiles and reference documents — tests/integration/test_guard_push_up_real_walls.py::test_guard_pretool_and_push_up_agree_with_real_lane_walls
- The orchestrator cannot edit a code package even with a manifest grant — tests/integration/test_orc_package_refusal_real_walls.py::test_orc_package_refusal_joins_real_lane_walls
- A compact handoff tolerates late transcript writes and starts at most once — tests/integration/test_zone_guard_stop_compact.py::test_stop_hook
- Shell keywords and substitutions are judged with the same working folder and refusal rules — tests/runtime/integration/test_zone_guard_shell_keywords.py::test_shell_lines
- Ref moves and remote mappings respect the session and Git configuration — tests/runtime/integration/test_zone_guard_ref_remotes.py::test_git_remote_ref_moves
- Post-tool checking restores outside writes while preserving allowed generated and receipt changes — tests/runtime/integration/test_zone_guard_shell_writes.py::test_shell_writes
- A lead heartbeat is written for active request calls — tests/runtime/integration/test_zone_guard_lead_heartbeat.py::test_pretool_lead_heartbeat
- Only eligible Wuji request and attempt folders launch snapshots — tests/runtime/integration/test_zone_guard_ccwuji_snapshot.py::test_stop_ccwuji_snapshot_not_started
- Every recorded decision matches the real entry in a temporary Git checkout — zone/tests/validation/test_hook_decisions.py::test_hook_decision
- The manifest checker and zone guard give hooks and shared distinct owners — zone/tests/validation/test_hook_owners.py::test_hook_owners
- A missing HEAD or ancestor at exit 128 logs a skip and leaves the worktree untouched — tests/runtime/integration/test_zone_guard_shell_writes.py::test_missing_head_logs_skip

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
            On a team whose manifest's [land] root_files holds jin.toml, an Edit, Write, MultiEdit or
            NotebookEdit under a worktree's validation/jin/ (matched case-folded) is refused to every
            session the pretool hook judges, the package-manager-only sessions below included: only ccjin
            writes there (jin_write.py, mode_packages.py); a Bash ccjin run is not refused.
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
            its step and end its turn; once it is idle the loop then types /refocus,
            /prepare-for-compact, /compact and /recover-from-compact, or, when the
            manifest's [v2] idle_mode is "clear", /refocus and /start-clean; not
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
unreadable_input.py), a command line tokens() cannot read, outside packages-only sessions (check_command; but a
runner's argument that inner_git re-feeds, with no dollar-quote, is cut at a comment-starting `#`: with
a ` ; ` or newline after it, the whole argument is judged with its comments taken out, else, with a backslash, the
whole argument, else, when it is unreadable, the part before the `#`; with no such `#` and no backslash it is data when it is unreadable and
holds no ` ; ` (no newline; a typed ` ; ` is judged too), which no shell runs any of, and over several lines the lines
before its quote that never closes are judged: judged_part.py), and pretool's stdin JSON nested too deep to parse
(zone_guard/main.py). A command whose substitutions would be judged more than 1024 times is refused too, as too much
to judge in the hook's time (judge_substitutions.py).
Hooks cost no tokens; only the text they add to a context does.
```
