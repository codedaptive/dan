from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_retire(t: Team, args):
    team = host.load_team(t, write=True)
    f = host.check_feature(args.feature)
    rec = team.get("features", {}).get(f)
    if not rec or not rec.get("approved"):
        host.sys.exit(f"feature '{f}' is not approved; its worktrees stay")
    wt, b = t.unit_wt(args.lane, f), t.unit_branch(args.lane, f)
    if wt.exists():
        r = host.git(t.repo, "worktree", "remove", wt, check=False)
        if r.returncode:
            host.sys.exit(f"{wt} was left in place: {r.stderr.strip()}")
    host.git(t.repo, "branch", "-D", b, check=False)
    if t.backup and host.git(t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
        host.git(t.repo, "push", "-q", "origin", "--delete", b, check=False)
    team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                 if (w["path"] if isinstance(w, dict) else w) != str(wt)]
    host.save_json(t.team_file, team)
    print(f"retired {wt.name}")
