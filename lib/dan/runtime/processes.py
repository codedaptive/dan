from __future__ import annotations

import calendar
import contextlib
import signal
import time

from dan.model.errors import ProcessError

from .resources import Resources


class Processes(Resources):
    def alive(self, pid):
        if not pid:
            return False

        return self.ports.proc.pid_alive(pid)

    def owner_matches(self, e) -> bool:
        pid, birth = e.get("pid"), e.get("birth")
        if not (self.alive(pid) and birth):
            return False
        started = self.proc_start(pid)
        return started is not None and (birth == started or _lstart_epoch(birth) == int(float(started)))

    def precise_kill(self, name, e):
        pid = e.get("pid")
        if not self.alive(pid):
            return True
        try:
            owned = self.owner_matches(e)
        except RuntimeError as ex:
            e["kill_refused"] = f"{self.stamp()} owner probe failed: {ex}"
            self.log(f"{name}: kill refused, owner probe failed: {ex}")
            return False
        if not owned:
            e["kill_refused"] = f"{self.stamp()} unknown owner: {pid} (start time differs or none recorded)"
            self.log(f"{name}: kill refused, unknown owner: {pid}")
            return False
        cmd, cwd = self.proc_command(pid), self.proc_cwd(pid)
        want_cwd = self.ports.files.realpath(e["cwd"])
        if not cmd or not cwd or e.get("match", "claude") not in cmd or self.ports.files.realpath(cwd) != want_cwd:
            e["kill_refused"] = f"{self.stamp()} unknown owner: {pid} is now '{cmd[:80]}' in '{cwd}'"
            self.log(f"{name}: kill refused, pid {pid} no longer matches the session")
            return False
        return self._end(name, pid)

    def _end(self, name, pid):
        self.log(f"{name}: TERM pid {pid}")
        with contextlib.suppress(ProcessError):
            self.ports.proc.signal(pid, signal.SIGTERM)
        gone = self.wait_gone(pid, self.KILL_WAIT)
        sigkill = getattr(signal, "SIGKILL", None)
        if gone or sigkill is None:
            return gone
        self.log(f"{name}: KILL pid {pid}")
        with contextlib.suppress(ProcessError):
            self.ports.proc.signal(pid, sigkill)
        return self.wait_gone(pid, 5)

    def proc_command(self, pid):
        return self.ports.proc.command(pid) or ""

    def proc_cwd(self, pid):
        return self.ports.proc.cwd(pid) or ""

    def proc_start(self, pid) -> str | None:
        birth = self.ports.proc.birth(pid)
        if birth is None and self.alive(pid):
            raise RuntimeError(f"pid {pid}: start time could not be read")
        return birth

    def wait_gone(self, pid, seconds):
        end = self.now() + seconds
        while self.now() < end:
            if not self.alive(pid):
                return True
            self.ports.clock.sleep(0.5)
        return not self.alive(pid)


def _lstart_epoch(token):
    try:
        return calendar.timegm(time.strptime(token, "%a %b %d %H:%M:%S %Y"))
    except (TypeError, ValueError):
        return None
