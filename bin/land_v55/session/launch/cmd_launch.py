from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_launch(t: Team, args):
    team = host.load_team(t)
    # Every launch starts from the current role templates.
    host.render_roles(t, team)
    sessions = host.load_json(t.sessions_file, {})
    targets = args.targets or ["all"]
    if "all" in targets:
        targets = [*t.staff(), *team["lanes"]]
    if "staff" in targets:
        targets = t.staff()
    for n in targets:
        if n in t.assistants and not t.managed(n):
            host.sys.exit(f"{n} is external: it runs its own session. Its role file is "
                     f"{t.home / 'roles' / (n + '.md')}")
    for n in targets:
        if n != "orc" and n not in team["lanes"] and n not in t.assistants:
            host.sys.exit(f"unknown target '{n}'. Assistants: {', '.join(t.assistants)}. "
                     f"Lanes: {', '.join(team['lanes'])}")
    if args.here and len(targets) != 1:
        host.sys.exit("--here runs exactly one session")
    for n in targets:
        cwd, display, agent, role, mode, model = host.launch_target(t, team, n)
        sid = sessions[n]["id"]
        if host.session_live(sid):
            host.say_line(f"{display}: already running")
            continue
        # The registry's recorded process counts too: a session started
        # fresh carries an id sessions.json may not hold.
        reg_e = host.load_json(host.registry_file(t), {}).get(n, {})
        if reg_e.get("state") == "awake" and host._rt().alive(reg_e.get("pid")):
            host.say_line(f"{display}: already running (pid {reg_e.get('pid')})")
            continue
        # A session started seconds ago may not show as a process yet.
        started = t.home / "launch" / f"{n}.started"
        if started.exists() and host.time.time() - started.stat().st_mtime < 120 and not args.dry_run:
            host.say_line(f"{display}: started less than two minutes ago; left alone")
            continue
        if n in team["lanes"] and not args.dry_run: host.say_zone_fallback(t, n, team["lanes"][n])
        had = host.transcript_exists(sid)
        resume = host.resume_here(display, cwd, sid, args.resume, had)
        if had and not resume and not args.dry_run:
            # Fresh by default: a new session reads its role, guide and handoff
            # instead of reloading a long history.
            sessions[n].setdefault("previous", []).append(sid)
            sid = str(host.uuid.uuid4())
            sessions[n]["id"] = sid
            host.save_json(t.sessions_file, sessions)
        script = host.write_launch_script(t, n, cwd, display, agent, role, mode, model, sid, resume,
                                     recover=had and not resume)
        how = "resume" if resume else ("fresh" if had else "new")
        group = host.window_for(t, team, n)
        profile = t.profile_of(n)
        if group and host.windows_mode() == "terminal":
            profile, group = group[1] or profile, None
        if args.dry_run:
            where = (f" in tmux {group[0]} ({group[1]})" if group else
                     (f" in {profile}" if profile else ""))
            host.say_line(f"{display}: would launch ({how}) {script}{where}")
            continue
        if group:
            gname, gprofile = group
            host.tmux_add(gname, display, script)
            started.touch()
            if args.here:
                if gprofile:
                    host.osa(f'tell application "{host.TERMINAL_APP}" to set current settings of selected tab of '
                        f'front window to settings set "{gprofile}"')
                host.say_line(f"{display}: started in tmux {gname}; attaching here")
                host.os.execv(host.TMUX, [host.TMUX, "-L", host.TMUX_SOCKET, "attach", "-t", f"={gname}"])
            if not host.tmux_attached(gname) and not host.os.environ.get("CODETEAM_NO_TERMINAL"):
                host.reserve_terminal_launch_slot(t.home / "launch" / "last-launch")
                host.open_terminal(f"exec '{host.TMUX}' -L {host.TMUX_SOCKET} attach -t '={gname}'", gprofile)
            host.say_line(f"{display}: launched ({how}) as a tab in {gname}")
            continue
        if args.here:
            # Run in this window (the double-clicked restart file).
            started.touch()
            if profile:
                host.osa(f'tell application "{host.TERMINAL_APP}" to set current settings of selected tab of '
                    f'front window to settings set "{profile}"')
            host.say_line(f"{display}: starting here ({how})")
            host.os.execv("/bin/bash", ["/bin/bash", "-l", str(script)])
        host.reserve_terminal_launch_slot(t.home / "launch" / "last-launch")
        host.open_terminal(f"/bin/bash -l '{script}'; exit", profile, script, title=display)
        started.touch()
        host.say_line(f"{display}: launched ({how})" + (f" in {profile}" if profile else ""))
