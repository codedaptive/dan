from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_status(t: Team, args):
    team = host.load_team(t)
    sessions = host.load_json(t.sessions_file, {})
    if t.lab:
        print(f"{t.product} (lab): lanes push straight to {t.base}")
    else:
        def ahead(lo, hi):
            return host.git(t.repo, "rev-list", "--count", f"{lo}..{hi}", check=False).stdout.strip() or "?"
        print(host.status_summary(t, ahead))
    for f, rec in team.get("features", {}).items():
        print(f"feature {f}: {rec.get('state', 'lanes')}; lanes {', '.join(rec.get('lanes', [])) or '-'}"
              + ("; approved" if rec.get("approved") else ""))
    for name, rec in team.get("pins", {}).items():
        pth = host.Path(rec["path"])
        head = host.out(pth, "rev-parse", "--short", "HEAD") if pth.exists() else "missing"
        print(f"pin {name}: {pth.name} at {head} ({rec['ref']})")
    for d in host.detached_worktrees(t, team):
        print(f"DETACHED: {d} is not on a branch")
    print(f"{'session':<24}{'state':<13}{'vs ' + t.target:<13}{'dirty':<7}last message")
    for n in ["orc", *t.assistants, *team["lanes"]]:
        cwd, display, *_ = host.launch_target(t, team, n)
        sid = sessions.get(n, {}).get("id", "")
        state = "external" if not t.managed(n) else (
            "running" if sid and host.session_live(sid) else (
                "resumable" if sid and host.transcript_here(cwd, sid) else "not started"))
        if not cwd.exists():
            print(f"{display:<24}{'no folder':<13}")
            continue
        where = host.lane_wt(t, n, team["lanes"][n]) if n in team["lanes"] else cwd
        is_git = host.git(where, "rev-parse", "--git-dir", check=False).returncode == 0
        dirty = len(host.git(where, "status", "--porcelain", check=False).stdout.splitlines()) if is_git else "-"
        rel = "-"
        if n in team["lanes"] and not team["lanes"][n].get("ref"):
            lr = host.git(where, "rev-list", "--left-right", "--count",
                     f"{t.target}...HEAD", check=False).stdout.split()
            if len(lr) == 2:
                rel = f"-{lr[0]} +{lr[1]}"
        ch = (t.general if n == "orc" else
              t.assistant_channel(n) if n in t.assistants else t.lane_channel(n))
        lines = ch.read_text().splitlines() if ch.exists() else []
        last = lines[-1][:16] if lines else "-"
        print(f"{display:<24}{state:<13}{rel:<13}{dirty!s:<7}{last}")
