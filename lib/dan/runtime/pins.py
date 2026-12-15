from __future__ import annotations

import sys
from pathlib import Path

from dan.runtime.git import git, head_branch, is_dirty, out, ref_exists

from .resources import Resources
from .team import Team


class Pins(Resources):
    def cmd_repin(self, t: Team, args):
        """Move the pin branch to the current tip of REF (default: its ref).
        A new ref gets a new folder named for it; `current` follows."""
        team = self.load_team(t, write=True)
        if args.pin not in t.pins:
            sys.exit(f"unknown pin '{args.pin}'. Pins: {', '.join(t.pins) or 'none'}")
        x = t.pins[args.pin]
        repo = self.expand(Path(x["repo"]))
        rec = team.get("pins", {}).get(args.pin)
        if not rec:
            sys.exit("pin not created yet; run init")
        ref = args.ref or rec["ref"]
        if not ref_exists(self.ports, repo, ref):
            sys.exit(f"ref {ref} not found in {repo}")
        old = Path(rec["path"])
        new = t.pin_path(args.pin, ref)
        if self.ports.files.exists(old) and is_dirty(self.ports, old):
            sys.exit(f"{old} has local changes; a pin stays read-only")
        if new != old and self.ports.files.exists(old):
            git(self.ports, repo, "worktree", "remove", old)
            team["created_worktrees"] = [
                w for w in team.get("created_worktrees", []) if (w["path"] if isinstance(w, dict) else w) != str(old)
            ]
        if not self.ports.files.exists(new):
            self.ensure_worktree(t, team, new, branch=t.pin_branch(), start=ref, repo=repo)
        if head_branch(self.ports, new) != t.pin_branch():
            sys.exit(f"{new} is not on {t.pin_branch()}")
        git(self.ports, new, "reset", "-q", "--hard", ref)
        self.link(t.pin_dir(args.pin) / "current", new)
        team["pins"][args.pin] = {"path": str(new), "ref": ref}
        self.save_json(t.team_file, team)
        print(
            f"{args.pin}: {new.name} on {t.pin_branch()} at {out(self.ports, new, 'rev-parse', '--short', 'HEAD')} ({ref})",
            file=self.ports.stdout(),
        )
