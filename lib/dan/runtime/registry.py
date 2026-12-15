from __future__ import annotations

import contextlib
import sys

from .resources import Resources
from .team import Team


class Registry(Resources):
    def _rt(self):
        if self._RT is None:
            self._RT = self.ports.process_tools()
        return self._RT

    def cmd_procreg(self, t: Team, args):
        """Run by the launch script: record the PID of its claude child and that process's start time. A failed
        start-time probe exits non-zero with "owner probe failed" and records nothing."""
        rt = self._rt()
        child = None
        for _ in range(20):
            r = self.ports.run(["pgrep", "-P", str(args.parent)], capture_output=True, text=True)
            for pid in r.stdout.split():
                if "claude" in rt.proc_command(int(pid)):
                    child = int(pid)
            if child:
                break
            self.ports.clock.sleep(1)
        try:
            birth = rt.proc_start(child) if child else None
        except RuntimeError as ex:
            sys.exit(f"{args.name}: owner probe failed: {ex}")
        if not birth:
            sys.exit(f"{args.name}: no claude child of {args.parent}")
        team = self.load_team(t)
        cwd = self.launch_target(t, team, args.name)[0]
        sid = self.load_json(t.sessions_file, {}).get(args.name, {}).get("id", "")
        with self.registry_txn(t) as reg:
            reg[args.name] = {
                "state": "awake",
                "pid": child,
                "birth": birth,
                "cwd": self.ports.files.realpath(cwd),
                "launched_at": self.ports.clock.now(),
                "sid": sid,
                "transcript": str(self.transcript_of(self.ports.files.realpath(cwd), sid)),
            }
        self.say_line(f"{args.name}: pid {child}")

    def launched_claude(self, t, n):
        """PID of the claude child of session n's launch script, or None."""
        rt = self._rt()
        script = str(t.home / "launch" / f"{n}.sh")
        for parent in self.ports.run(["pgrep", "-f", script], capture_output=True, text=True).stdout.split():
            for pid in self.ports.run(["pgrep", "-P", parent], capture_output=True, text=True).stdout.split():
                if "claude" in rt.proc_command(int(pid)):
                    return int(pid)
        return None

    @staticmethod
    def registry_file(t):
        return t.home / "registry.json"

    @contextlib.contextmanager
    def registry_txn(self, t):
        """Read, change and save the registry under one lock. A read held across slow
        work (make warm, an /exit wait) and saved afterwards erased the pids procreg
        recorded meanwhile (2026-10-21: nine lanes left at "launching" with no pid)."""

        with self.locked(self.registry_file(t).parent / "registry.lock"):
            reg = self.load_json(self.registry_file(t), {})
            yield reg
            self.save_json(self.registry_file(t), reg)

    def settle_launching(self, t, team):
        """A "launching" entry: awake with its pid once its claude runs; asleep again if
        nothing came up within LAUNCH_GRACE_MIN, so wake can try once more. A failed start-time probe is said and
        leaves that entry untouched this round: a pid is never recorded without its token."""
        for n, e in sorted(self.load_json(self.registry_file(t), {}).items()):
            if e.get("state") != "launching":
                continue
            pid = self.launched_claude(t, n)
            # No start token means the child is already gone: treated as not yet launched.
            try:
                birth = self._rt().proc_start(pid) if pid else None
            except RuntimeError as ex:
                self.say_line(f"{n}: owner probe failed: {ex}")
                continue
            with self.registry_txn(t) as reg:
                cur = reg.get(n, {})
                if cur.get("state") != "launching":
                    continue
                if pid and birth:
                    cwd = self.launch_target(t, team, n)[0]
                    sid = self.load_json(t.sessions_file, {}).get(n, {}).get("id", "")
                    cur.update(
                        state="awake",
                        pid=pid,
                        birth=birth,
                        cwd=self.ports.files.realpath(cwd),
                        launched_at=self.ports.clock.now(),
                        sid=sid,
                        transcript=str(self.transcript_of(self.ports.files.realpath(cwd), sid)),
                        launching_since=None,
                    )
                    self.say_line(f"{n}: launching -> awake, pid {pid}")
                elif self.ports.clock.now() - (cur.get("launching_since") or 0) > self.LAUNCH_GRACE_MIN * 60:
                    cur.update(
                        state="asleep",
                        pid=None,
                        birth=None,
                        asleep_since=self.ports.clock.now(),
                        slept_by="launch never came up",
                        launching_since=None,
                    )
                    self.say_line(f"{n}: launching -> asleep (no session came up)")

    def transcript_of(self, cwd, sid):
        import re as _re

        slug = _re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
        return self.home() / ".claude" / "projects" / slug / f"{sid}.jsonl"
