from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_drop(t: Team, args):
    team = host.load_team(t, write=True)
    path = team.get("snapshots", {}).pop(f"{args.lane}/{args.name}", None)
    if not path:
        host.sys.exit(f"no snapshot '{args.name}' in lane {args.lane}")
    host.git(t.repo, "worktree", "remove", "--force", path, check=False)
    host.git(t.repo, "branch", "-D", f"snap/{args.lane}/{args.name}", check=False)
    team["created_branches"] = [b for b in team.get("created_branches", [])
                                if (b["name"] if isinstance(b, dict) else b) != f"snap/{args.lane}/{args.name}"]
    team["created_worktrees"] = [w for w in team.get("created_worktrees", [])
                                 if (w["path"] if isinstance(w, dict) else w) != path]
    host.save_json(t.team_file, team)
    print(f"dropped {path}")
