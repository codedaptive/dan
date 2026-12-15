from __future__ import annotations

import contextlib
import sys

from dan.runtime.git import git, ref_exists, short

from .resources import Resources
from .team import Team


class Snapshots(Resources):
    def cmd_drop(self, t: Team, args):
        team = self.load_team(t, write=True)
        path = team.get("snapshots", {}).pop(f"{args.lane}/{args.name}", None)
        if not path:
            sys.exit(f"no snapshot '{args.name}' in lane {args.lane}")
        git(self.ports, t.repo, "worktree", "remove", "--force", path, check=False)
        git(self.ports, t.repo, "branch", "-D", f"snap/{args.lane}/{args.name}", check=False)
        team["created_branches"] = [
            b
            for b in team.get("created_branches", [])
            if (b["name"] if isinstance(b, dict) else b) != f"snap/{args.lane}/{args.name}"
        ]
        team["created_worktrees"] = [
            w for w in team.get("created_worktrees", []) if (w["path"] if isinstance(w, dict) else w) != path
        ]
        self.save_json(t.team_file, team)
        print(f"dropped {path}", file=self.ports.stdout())

    def cmd_snapshot(self, t: Team, args):
        """A disposable run copy at REF inside the lane's folder:
        workcrews/<lane>/<repo>-<ref>-<name>, on branch snap/<lane>/<name>."""
        team = self.load_team(t, write=True)
        if args.lane not in team["lanes"]:
            sys.exit(f"unknown lane '{args.lane}'")
        ref = args.ref
        if not ref_exists(self.ports, t.repo, ref):
            sys.exit(f"ref {ref} not found")
        name = args.name or f"run{self.local_now():%m%d%H%M%S}"
        path = t.lane_dir(args.lane) / f"{t.repo_name}-{short(ref)}-{name}"
        with contextlib.redirect_stdout(self.ports.stderr()):  # stdout carries only the path
            self.ensure_worktree(t, team, path, branch=f"snap/{args.lane}/{name}", start=ref)
        team.setdefault("snapshots", {})[f"{args.lane}/{name}"] = str(path)
        self.save_json(t.team_file, team)
        print(path, file=self.ports.stdout())
