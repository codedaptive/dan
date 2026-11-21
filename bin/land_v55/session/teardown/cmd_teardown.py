from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_teardown(t: Team, args):
    team = host.load_team(t)
    sessions = host.load_json(t.sessions_file, {})
    worktrees = [w if isinstance(w, dict) else {"path": w, "repo": str(t.repo)}
                 for w in team.get("created_worktrees", [])]
    branches = [b if isinstance(b, dict) else {"name": b, "repo": str(t.repo)}
                for b in team.get("created_branches", [])]
    print(f"codeteam teardown {t.product}")
    print(f"  sessions: {len(sessions)}; worktrees: {len(worktrees)}; "
          f"branches: {', '.join(b['name'] for b in branches)}")
    # CodeGraph roots to unregister: the team's created worktrees (init pinned the standing ones) and anything under
    # workcrews/, where CodeGraph registered request worktrees on its own. Teardown deletes both, and a registered
    # root whose folder is gone would linger in CodeGraph's project list.
    codegraph_scopes = [*(w["path"] for w in worktrees), t.root / "workcrews"]
    if args.dry_run:
        for w in worktrees:
            host.say_line(f"would remove worktree {w['path']}")
        for b in branches:
            host.say_line(f"would delete branch {b['name']}")
        host.say_line(f"would remove {t.home}")
        host.unregister_codegraph(codegraph_scopes, dry_run=True)
        return
    for n, s in sessions.items():
        sid = s.get("id", "")
        if sid and host.session_live(sid):
            host.subprocess.run(["pkill", "-TERM", "-f", sid])
            host.say_line(f"{n}: stopped" if host.wait_for_exit(sid) else f"{n}: STILL RUNNING")
    host.unregister_codegraph(codegraph_scopes)
    for w in worktrees:
        if host.Path(w["path"]).exists():
            r = host.git(w["repo"], "worktree", "remove", "--force", w["path"], check=False)
            host.say_line(f"worktree {host.Path(w['path']).name}: " +
                     ("removed" if r.returncode == 0 else r.stderr.strip()))
    for b in branches:
        repo, name = b["repo"], b["name"]
        r = host.git(repo, "branch", "-D", name, check=False)
        host.git(repo, "config", "--unset", f"branch.{name}.pushRemote", check=False)
        host.say_line(f"branch {name}: " + ("deleted" if r.returncode == 0 else r.stderr.strip()))
        host.remote_backup_warning(t, repo, name)
    # Remove only the folders codeteam makes. A team folder can also hold
    # things codeteam did not create (a clone, data folders); those stay.
    if t.team_file.exists():
        # In design/, only the session folders: the base checkout is not codeteam's.
        owned = [t.home, t.root / "workcrews", t.restart_file(),
                 *[t.session_dir(n) for n in t.staff()],
                 *[t.tier_dir(x) for x in t.tiers() if x != "design"],
                 t.tier_dir("design") / "agent-memory",
                 *[t.pin_dir(n) for n in t.pins]]
        for d in owned:
            if d.is_file():
                d.unlink()
            elif d.exists():
                host.shutil.rmtree(d, ignore_errors=True)
                host.say_line(f"removed {d}")
        if t.root.exists() and not any(t.root.iterdir()):
            t.root.rmdir()
