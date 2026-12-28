from __future__ import annotations

import signal
from pathlib import Path

from dan.model.errors import ProcessError
from dan.runtime.git import git
from dan.runtime.init.login_agents import login_agents

from .resources import Resources
from dan.ports.files import is_file
from .team import Team


class Teardown(Resources):
    def _terminate(self, sid) -> None:
        for pid in self.ports.proc.find(sid):
            try:
                self.ports.proc.signal(pid, signal.SIGTERM)
            except ProcessError:
                continue

    def cmd_teardown(self, t: Team, args):
        team = self.load_team(t)
        sessions = self.load_json(t.sessions_file, {})
        worktrees = [
            w if isinstance(w, dict) else {"path": w, "repo": str(t.repo)} for w in team.get("created_worktrees", [])
        ]
        branches = [
            b if isinstance(b, dict) else {"name": b, "repo": str(t.repo)} for b in team.get("created_branches", [])
        ]
        print(f"codeteam teardown {t.product}", file=self.ports.stdout())
        print(
            f"  sessions: {len(sessions)}; worktrees: {len(worktrees)}; "
            f"branches: {', '.join(b['name'] for b in branches)}",
            file=self.ports.stdout(),
        )
        codegraph_scopes = [*(w["path"] for w in worktrees), t.root / "workcrews"]
        agents = login_agents(self.ports, t.manifest)
        if args.dry_run:
            for w in worktrees:
                self.say_line(f"would remove worktree {w['path']}")
            for b in branches:
                self.say_line(f"would delete branch {b['name']}")
            for path, _ in agents:
                self.say_line(f"would remove {path}")
            self.say_line(f"would remove {t.home}")
            self.unregister_codegraph(codegraph_scopes, dry_run=True)
            return
        for n, s in sessions.items():
            sid = s.get("id", "")
            if sid and self.session_live(sid):
                self._terminate(sid)
                self.say_line(f"{n}: stopped" if self.wait_for_exit(sid) else f"{n}: STILL RUNNING")
        self.unregister_codegraph(codegraph_scopes)
        for w in worktrees:
            if self.ports.files.exists(Path(w["path"])):
                r = git(self.ports, w["repo"], "worktree", "remove", "--force", w["path"], check=False)
                self.say_line(
                    f"worktree {Path(w['path']).name}: " + ("removed" if r.returncode == 0 else r.stderr.strip())
                )
        for b in branches:
            repo, name = b["repo"], b["name"]
            r = git(self.ports, repo, "branch", "-D", name, check=False)
            git(self.ports, repo, "config", "--unset", f"branch.{name}.pushRemote", check=False)
            self.say_line(f"branch {name}: " + ("deleted" if r.returncode == 0 else r.stderr.strip()))
        for path, _ in agents:
            label = path.stem
            if not self.ports.launchd.unload(label):
                self.say_line(f"{label}: still loaded")
            if self.ports.files.exists(path):
                self.ports.files.remove(path)
                self.say_line(f"removed {path}")
        if self.ports.files.exists(t.team_file):
            owned = [
                t.home,
                t.root / "workcrews",
                t.restart_file(),
                *[t.session_dir(n) for n in t.staff()],
                *[t.tier_dir(x) for x in t.tiers() if x != "design"],
                t.tier_dir("design") / "agent-memory",
                *[t.pin_dir(n) for n in t.pins],
            ]
            for d in owned:
                if is_file(self.ports.files, d):
                    self.ports.files.remove(d)
                elif self.ports.files.exists(d):
                    self.ports.remove_tree(d, ignore_errors=True)
                    self.say_line(f"removed {d}")
            if self.ports.files.exists(t.root) and not any(self.children(t.root)):
                self.ports.rmdir(t.root)

    def wait_for_exit(self, sid, timeout=15.0):
        """LIFTED idea (wait_for_process_exit): confirm the session is gone
        before its worktree is removed."""
        end = self.ports.clock.now() + timeout
        while self.ports.clock.now() < end:
            if not self.session_live(sid):
                return True
            self.ports.clock.sleep(0.5)
        return False
