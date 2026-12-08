from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def write_launch_script(t, name, cwd, display, agent, role, mode, model, sid, resume, recover=False) -> Path:
    host.ensure_jj_config(t)   # under [land] v55 the team's jj config exists before any session starts
    flags = []
    if agent:
        flags += ["--agent", agent]
    if model:
        flags += ["--model", model]
    if t.effort_of(name):
        flags += ["--effort", t.effort_of(name)]
    if mode:
        flags += ["--permission-mode", mode]
    if t.isolate:
        # Verified 2026-10-13: these two flags take a session from 130 MCP
        # tools (the user's Moot estate, user plugins) to none.
        flags += ["--setting-sources", "project,local", "--strict-mcp-config"]
    # Auto memory is per repository, shared by every worktree; each session
    # gets its own in its ledger instead.
    settings = {"autoMemoryDirectory": str(t.ledger(name) / "memory" / "auto"),
                # isolation: worktree cuts request worktrees from the session's own head
                "worktree": {"baseRef": "head"},
                # Metrics plus the oldest open question for the user.
                "statusLine": {"type": "command",
                               "command": f"'{host.TOOL_DIR / 'bin' / 'codeteam-statusline'}' '{t.home / 'questions.md'}'"}}
    # Auto-compaction: Claude Code's default unless the manifest sets a window
    # (Bob, 2026-10-25). Subagents inherit this window; their agent file can only lower it.
    if t.compact_window_of(name):
        settings["autoCompactWindow"] = t.compact_window_of(name)
    # Prompt cache: every codeteam-launched session (orchestrator, designer, staff,
    # zone coordinators) is long-running and wakes on mail, so it gets the 1-hour
    # cache; subagents keep Claude Code's 5-minute default (Bob, 2026-10-25).
    # A manifest can set session_cache_ttl = "5m" to turn this off.
    settings["promptCacheTtl"] = t.m.get("session_cache_ttl", "1h")
    # Auto mode's classifier blocked lanes' normal accept step (squash, then
    # push-up to exchange) several times (2026-10-24). It reads autoMode only from
    # user settings or --settings, so each session is told here what the team's
    # infrastructure and workflow are. Prose, read by the classifier.
    settings["autoMode"] = {"environment": ["$defaults"] + host.AUTO_MODE_ENVIRONMENT}
    if display in host.os.environ.get("CODETEAM_RC_OFF", "").split(","):
        settings["remoteControlAtStartup"] = False
    flags += ["--settings", host.json.dumps(settings)]
    if host.MCP_FILE.exists():
        flags += ["--mcp-config", str(host.MCP_FILE)]
    # A lane adds its lane folder (ledger, scratchpad). On a v5.5 team whose zone
    # folder is ready, that is not the folder it starts in (its zone folder);
    # otherwise it starts in its lane folder. The orchestrator and staff read
    # the whole team folder.
    team_lanes = host.load_json(t.team_file, {}).get("lanes", {})
    flags += ["--add-dir", str(t.lane_dir(name) if name in team_lanes else t.root)]
    flags += ["--name", display, "--append-system-prompt-file", str(role)]
    if resume:
        # A resumed session needs a prompt, or it opens and waits for typing.
        flags += ["--resume", sid, f"You have been woken. Run `{t.cmd('watch')} {name} --now`: "
                  "it prints the messages waiting in your inbox. Carry out the requests in them, as your role file directs, then end your turn."]
    elif recover:
        flags += ["--session-id", sid,
                  f"You are starting fresh. Run /recover-from-compact to pick up your handoff "
                  f"(a copy is in {t.ledger(name) / 'reports' / 'handoff.md'}). Then run "
                  f"`{t.cmd('watch')} {name} --now` and carry out the requests it prints, as your role file directs. "
                  f"When the work is done or waiting on others, end your turn."]
    else:
        flags += ["--session-id", sid, "Start your first task."]
    # shlex.quote: a flag may hold an apostrophe (the autoMode prose does).
    cmd = " ".join(host.shlex.quote(str(f)) for f in [host.CLAUDE_BIN, *flags])
    env = "".join(f"export {k}='{t.expand(v)}'\n" for k, v in host.session_env(t).items())
    env += f"mkdir -p '{t.scratchpad(name)}' '{t.ledger(name) / 'memory' / 'auto'}'\n"
    env += f"export TMPDIR='{t.scratchpad(name)}/'\n"
    # Sessions start from a login bash whose PATH puts the system Python 3.9
    # first; tools here need a current Python, Homebrew's.
    env += 'export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"\n'
    # Claude Code's own temp files (it appends /claude-<uid>/).
    env += f"export CLAUDE_CODE_TMPDIR='{t.scratchpad(name)}'\n"
    # Each session commits under its own name (Coord-<lane>, Nagatha, Orc-Moot),
    # so a commit shows which session made it. Email stays from git config.
    env += f"export GIT_AUTHOR_NAME='{display}'\nexport GIT_COMMITTER_NAME='{display}'\n"
    env += f"export CODETEAM_SESSION='{name}'\n"
    env += f"export CODETEAM_HOME='{host.TOOL_DIR}'\n"
    # For the zone guard's hooks: the manifest to post with, the window to measure against.
    env += f"export CODETEAM_MANIFEST='{t.manifest}'\n"
    # A model ID Claude Code doesn't recognize (gpt-* through MiniLLM) is assumed to
    # have 200k, which also caps every subagent the session spawns. A manifest's
    # gpt_context_tokens sets the real window for those sessions (2026-10-25).
    gpt_ctx = t.m.get("gpt_context_tokens")
    if gpt_ctx and str(model or "").lower().startswith("gpt-"):
        env += f"export CLAUDE_CODE_MAX_CONTEXT_TOKENS='{int(gpt_ctx)}'\n"
    ctx_window = t.compact_window_of(name) or (int(gpt_ctx) if gpt_ctx and str(model or "").lower().startswith("gpt-") else host.default_ctx_window(model))
    ctx_window = host.compaction_point(t, ctx_window)
    env += f"export CODETEAM_CTX_WINDOW='{ctx_window}'\n"
    # The model and effort the session launched with, for the effort-mode hook (2026-10-31).
    env += f"export CODETEAM_MODEL='{model or ''}'\n"
    env += f"export CODETEAM_EFFORT='{t.effort_of(name) or ''}'\n"
    # PATH starts with session_path_head's folders: under [land] v55 on jj history the jj wrapper leads, so every `jj`
    # a session runs gets the team's config (SPEC v5.5 §11), and a ccwuji team (history = "ccwuji") gets no wrapper.
    # JJ_CONFIG is unset under every v55 team, so on jj history only the wrapper sets it (R-28 item 4).
    env += f'export PATH="{":".join(host.session_path_head(t))}:$PATH"\n'
    if host.land_v55(t):
        env += "unset JJ_CONFIG\n"
    if name in team_lanes:
        env += f"export CODETEAM_ZONE='{team_lanes[name].get('path', '')}'\n"
        if team_lanes[name].get("test"):   # the lane's own zone-test command (zone.mk's ZONE_TEST)
            env += f"export ZONE_TEST={host.shlex.quote(team_lanes[name]['test'])}\n"
        # More folders or files the lane owns. The zone guard reads the lane's owns from team.json first; this
        # variable is its fallback.
        if team_lanes[name].get("owns"):
            env += f"export CODETEAM_OWNS='{':'.join(team_lanes[name]['owns'])}'\n"
        env += f"export CODETEAM_EXCHANGE='{t.ex_wt()}'\n"
        env += f"export CODETEAM_SWT='{host.lane_wt(t, name, team_lanes[name])}'\n"
        # GNU make reads MAKEFILES before the repo Makefile, so zone-test,
        # zone-test-status and warm work in every worktree of the repo.
        env += f"export MAKEFILES='{host.TOOL_DIR}/zone/zone.mk'\n"
    script = t.home / "launch" / f"{name}.sh"
    # LIFTED (launch_bilby): login shell; stale settings.local.json removed;
    # the window stays open on a non-zero exit so the user can read the error.
    script.write_text(
        "#!/bin/bash -l\n"
        f"cd '{cwd}' || {{ echo 'missing {cwd}'; read -n 1; exit 1; }}\n"
        "# A stale settings.local.json is removed only from a .claude codeteam made.\n"
        "[ \"$(cat .claude/.gitignore 2>/dev/null)\" = '*' ] && rm -f .claude/settings.local.json\n"
        f"{env}"
        "# Record the session's PID (the claude child of this script) for the idle tick.\n"
        f"( sleep 3; {t.cmd('procreg')} {name} --parent $$ >/dev/null 2>&1 ) &\n"
        f"{cmd}\n"
        "EXIT_CODE=$?\n"
        "# 0 = exited; 143 = stopped by `codeteam sleep` (SIGTERM). Both are clean.\n"
        "if [ $EXIT_CODE -ne 0 ] && [ $EXIT_CODE -ne 143 ]; then\n"
        f"  echo \"{display} exited with error ($EXIT_CODE). Press any key to close.\"\n"
        "  read -n 1\n"
        "fi\n")
    script.chmod(0o755)
    return script
