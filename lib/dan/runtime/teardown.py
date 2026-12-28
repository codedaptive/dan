from __future__ import annotations

from pathlib import Path

from dan.runtime.git import git
from dan.runtime.init.login_agents import login_agents

from .resources import Resources
from dan.ports.files import is_file
from .team import Team


class Teardown(Resources):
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
        left = {}
        for n, s in sessions.items():
            sid = s.get("id", "")
            if sid and (cwds := self._stop_session(t, n, sid)) is not None:
                left[n] = cwds
        free = self._free_worktrees(worktrees, left)
        self.unregister_codegraph([w["path"] for w in free] + ([] if left else [t.root / "workcrews"]))
        self._remove_worktrees(free)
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
        if left:
            self.say_line(f"kept {t.home}: {', '.join(left)} still running")
        elif self.ports.files.exists(t.team_file):
            self._remove_owned(t)

    def _stop_session(self, t: Team, n, sid) -> list[str] | None:
        record = self.load_json(self.registry_file(t), {}).get(n) or {}
        if record.get("pid") and self._rt().alive(record["pid"]):
            if self._kill_recorded(t, n):
                return None
        elif self.session_live(sid):
            self.say_line(f"{n}: running but not in the registry; stop it by hand (no pattern kill)")
        else:
            return None
        pids = [pid for pid in [record.get("pid"), *self.ports.proc.find(sid)] if self._rt().alive(pid)]
        read = [self.ports.proc.cwd(pid) for pid in pids]
        if not read or not all(read):
            return []
        return [self.ports.files.realpath(cwd) for cwd in [*read, record.get("cwd")] if cwd]

    def _kill_recorded(self, t: Team, n) -> bool:
        with self.registry_txn(t) as reg:
            reg[n].pop("kill_refused", None)
            gone = self._rt().precise_kill(n, reg[n])
            if gone:
                reg[n].update(
                    state="asleep", pid=None, birth=None, asleep_since=self.ports.clock.now(), slept_by="teardown"
                )
            refused = reg[n].get("kill_refused")
        if gone:
            self.say_line(f"{n}: stopped")
        elif refused:
            self.say_line(f"{n}: kill refused ({refused.partition(' ')[2]}); left, worktree kept")
        else:
            self.say_line(f"{n}: STILL RUNNING; left, worktree kept")
        return gone

    def _free_worktrees(self, worktrees, left) -> list[dict]:
        unknown = [n for n, cwds in left.items() if not cwds]
        free = []
        for w in worktrees:
            path = Path(w["path"])
            root = self.ports.files.realpath(path)
            users = [n for n, cwds in left.items() if any(Path(cwd).is_relative_to(root) for cwd in cwds)]
            if not (users or unknown) or not self.ports.files.exists(path):
                free.append(w)
            elif users:
                self.say_line(f"worktree {path.name}: kept, {', '.join(users)} still running")
            else:
                self.say_line(f"worktree {path.name}: kept, cwd of {', '.join(unknown)} unknown")
        return free

    def _remove_worktrees(self, worktrees):
        for w in worktrees:
            path = Path(w["path"])
            if not self.ports.files.exists(path):
                continue
            r = git(self.ports, w["repo"], "worktree", "remove", "--force", w["path"], check=False)
            self.say_line(f"worktree {path.name}: " + ("removed" if r.returncode == 0 else r.stderr.strip()))

    def _remove_owned(self, t: Team):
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
