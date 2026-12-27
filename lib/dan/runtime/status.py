from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from dan.manifest.landing import landing
from dan.runtime.git import git, head_branch, out
from dan.runtime.init.plan import detached_on_base

from .resources import Resources
from .team import Team


class _BranchTeam(Protocol):
    """What status_summary reads of a team (bin/codeteam's Team)."""

    product: str
    base: str
    integration: str
    exchange: str


class Status(Resources):
    def cmd_status(self, t: Team, args):
        team = self.load_team(t)
        sessions = self.load_json(t.sessions_file, {})
        if t.lab:
            print(f"{t.product} (lab): lanes push straight to {t.base}", file=self.ports.stdout())
        else:

            def ahead(lo, hi):
                return git(self.ports, t.repo, "rev-list", "--count", f"{lo}..{hi}", check=False).stdout.strip() or "?"

            print(self.status_summary(t, ahead), file=self.ports.stdout())
        for f, rec in team.get("features", {}).items():
            print(
                f"feature {f}: {rec.get('state', 'lanes')}; lanes {', '.join(rec.get('lanes', [])) or '-'}"
                + ("; approved" if rec.get("approved") else ""),
                file=self.ports.stdout(),
            )
        for name, rec in team.get("pins", {}).items():
            pth = Path(rec["path"])
            head = out(self.ports, pth, "rev-parse", "--short", "HEAD") if self.ports.files.exists(pth) else "missing"
            print(f"pin {name}: {pth.name} at {head} ({rec['ref']})", file=self.ports.stdout())
        for d in self.detached_worktrees(t, team):
            print(f"DETACHED: {d} is not on a branch", file=self.ports.stdout())
        print(f"{'session':<24}{'state':<13}{'vs ' + t.target:<13}{'dirty':<7}last message", file=self.ports.stdout())
        for n in ["orc", *t.assistants, *team["lanes"]]:
            cwd, display, *_ = self.launch_target(t, team, n)
            sid = sessions.get(n, {}).get("id", "")
            state = (
                "external"
                if not t.managed(n)
                else (
                    "running"
                    if sid and self.session_live(sid)
                    else ("resumable" if sid and self.transcript_here(cwd, sid) else "not started")
                )
            )
            if not self.ports.files.exists(cwd):
                print(f"{display:<24}{'no folder':<13}", file=self.ports.stdout())
                continue
            where = self.lane_wt(t, n, team["lanes"][n]) if n in team["lanes"] else cwd
            is_git = git(self.ports, where, "rev-parse", "--git-dir", check=False).returncode == 0
            dirty = len(git(self.ports, where, "status", "--porcelain", check=False).stdout.splitlines()) if is_git else "-"
            rel = "-"
            if n in team["lanes"] and not team["lanes"][n].get("ref"):
                lr = git(
                    self.ports, where, "rev-list", "--left-right", "--count", f"{t.target}...HEAD", check=False
                ).stdout.split()
                if len(lr) == 2:
                    rel = f"-{lr[0]} +{lr[1]}"
            ch = t.general if n == "orc" else t.assistant_channel(n) if n in t.assistants else t.lane_channel(n)
            lines = self.ports.files.read_text(ch).splitlines() if self.ports.files.exists(ch) else []
            last = lines[-1][:16] if lines else "-"
            print(f"{display:<24}{state:<13}{rel:<13}{dirty!s:<7}{last}", file=self.ports.stdout())

    def detached_worktrees(self, t, team):
        """Every worktree codeteam knows of that is not on a branch, except a landing team's t.repo detached on its
        base, which is where init keeps it."""
        paths = [Path(w["path"] if isinstance(w, dict) else w) for w in team.get("created_worktrees", [])]
        if not (landing(t) and detached_on_base(self.ports, t)):
            paths.insert(0, t.repo)
        return [p_ for p_ in paths if self.ports.files.exists(p_) and not head_branch(self.ports, p_)]

    def status_summary(self, t: _BranchTeam, ahead: Callable[[str, str], str]) -> str:
        """cmd_status's branch line, called only for a team that is not a lab (a lab's line is cmd_status's own).
        ahead(lo, hi) is cmd_status's count of commits on hi not on lo. With [land] enabled there is no exchange branch,
        so the line gives integration against the base only; without it, it adds exchange against integration."""
        line = f"{t.product}: {t.integration} is {ahead(t.base, t.integration)} ahead of {t.base}"
        if landing(t):
            return line
        return f"{line}; {t.exchange} is {ahead(t.integration, t.exchange)} ahead of {t.integration}"
