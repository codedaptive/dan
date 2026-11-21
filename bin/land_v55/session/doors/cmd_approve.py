from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


# ---- approval and retirement
def cmd_approve(t: Team, args):
    team = host.load_team(t, write=True)
    f = host.check_feature(args.feature)
    rec = team.get("features", {}).get(f)
    if not rec:
        host.sys.exit(f"unknown feature '{f}'")
    if not t.lab and rec["state"] == "lanes":
        host.sys.exit(f"feature '{f}' is not on {t.integration} yet")
    rec["approved"] = True
    host.save_json(t.team_file, team)
    # The sweep retires approved features' worktrees itself; start it now (DS5).
    host.subprocess.Popen([host.sys.executable, host.os.path.realpath(host.__file__), "sweep-accepted", str(t.manifest)],
                     stdout=host.subprocess.DEVNULL, stderr=host.subprocess.DEVNULL, start_new_session=True)
    print(f"feature {f} approved; its worktrees are being retired")
