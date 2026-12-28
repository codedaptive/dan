from __future__ import annotations

import contextlib
import sys

from dan.model.errors import ProcessError

from .resources import Resources
from .team import Team


class Registry(Resources):
    def _rt(self):
        if self._RT is None:
            self._RT = self.ports.process_tools()
        return self._RT

    def cmd_procreg(self, t: Team, args):
        rt = self._rt()
        child = None
        for _ in range(20):
            for pid in self.ports.proc.children(int(args.parent)):
                if "claude" in rt.proc_command(pid):
                    child = pid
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
        rt = self._rt()
        script = str(t.home / "launch" / f"{n}.sh")
        for parent in self.ports.proc.find(script):
            for pid in self.ports.proc.children(parent):
                if "claude" in rt.proc_command(pid):
                    return pid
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

    def stop_recorded(self, t, n, slept_by) -> tuple[bool, str]:
        """Kill n's recorded process and mark it asleep once gone. Returns whether it is gone and,
        when the kill was refused, why."""
        with self.registry_txn(t) as reg:
            reg[n].pop("kill_refused", None)
            gone = self._rt().precise_kill(n, reg[n])
            if gone:
                reg[n].update(
                    state="asleep", pid=None, birth=None, asleep_since=self.ports.clock.now(), slept_by=slept_by
                )
            return gone, reg[n].get("kill_refused", "").partition(" ")[2]

    @staticmethod
    def unrecorded_line(n, record, sid) -> str:
        """The line for session sid found running while n's registry record has no live pid."""
        if not record:
            return f"{n}: running but not in the registry; stop it by hand (no pattern kill)"
        pid = record.get("pid")
        status = record.get("state")
        state = f"pid {pid} is dead" if pid else "shows it asleep" if status == "asleep" else f"has no pid ({status})"
        return f"{n}: registry {state}, but session {sid} is running; stop it by hand (no pattern kill)"

    def settle_launching(self, t, team):
        for n, e in sorted(self.load_json(self.registry_file(t), {}).items()):
            if e.get("state") != "launching":
                continue
            try:
                pid = self.launched_claude(t, n)
                birth = self._rt().proc_start(pid) if pid else None
            except (RuntimeError, ProcessError) as ex:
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
