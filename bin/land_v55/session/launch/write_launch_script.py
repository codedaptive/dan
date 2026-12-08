from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def write_launch_script(t, name, cwd, display, agent, role, mode, model, sid, resume, recover=False) -> Path:
    host.ensure_jj_config(t)   # under [land] v55 the team's jj config exists before any session starts
    flags = host.launch_flags(t, name, agent, mode, model)
    flags += ["--settings", host.json.dumps(host.launch_settings(t, name, display))]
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
    exports = host.launch_exports(t, name, display, model)
    manifest_env = len(host.session_env(t))   # launch_exports' first entries, single-quoted whatever their name
    # The scratchpad and auto-memory folders are made after session_env's exports, before TMPDIR points into them.
    env = ("".join(f"export {k}='{v}'\n" for k, v in exports[:manifest_env])
           + f"mkdir -p '{t.scratchpad(name)}' '{t.ledger(name) / 'memory' / 'auto'}'\n"
           + "".join(_line(k, v) for k, v in exports[manifest_env:]))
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


def _line(key: str, value: str | None) -> str:
    """One launch_exports entry as a script line: None unsets; PATH is double-quoted so the shell expands its $HOME
    and $PATH; ZONE_TEST is a command, so shlex-quoted; every other value single-quoted."""
    if value is None:
        return f"unset {key}\n"
    if key == "PATH":
        return f'export PATH="{value}"\n'
    if key == "ZONE_TEST":
        return f"export ZONE_TEST={host.shlex.quote(value)}\n"
    return f"export {key}='{value}'\n"
