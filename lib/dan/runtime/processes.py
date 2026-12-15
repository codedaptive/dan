from __future__ import annotations

import signal

from .resources import Resources


class Processes(Resources):
    def alive(self, pid):
        if not pid:
            return False

        return self.ports.proc.pid_alive(pid)

    def owner_matches(self, e) -> bool:
        """True only when the entry's pid is alive and its start time equals its birth.

        The birth is the start time recorded with the pid: by codeteam-rt register, and by
        bin/codeteam's procreg and settle_launching. A failed probe is not a mismatch: proc_start's RuntimeError
        propagates to the caller.
        """
        pid, birth = e.get("pid"), e.get("birth")
        return bool(self.alive(pid) and birth and self.proc_start(pid) == birth)

    def precise_kill(self, name, e):
        """Kill exactly one process: the PID recorded at launch, after checking its start time, command and cwd
        are still that session's. A failed owner probe sends no signal and records "owner probe failed" in
        e["kill_refused"]."""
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
        if e.get("match", "claude") not in cmd or self.ports.files.realpath(cwd) != want_cwd:
            e["kill_refused"] = f"{self.stamp()} unknown owner: {pid} is now '{cmd[:80]}' in '{cwd}'"
            self.log(f"{name}: kill refused, pid {pid} no longer matches the session")
            return False
        self.log(f"{name}: TERM pid {pid}")
        self.ports.kill(pid, signal.SIGTERM)
        if self.wait_gone(pid, self.KILL_WAIT):
            return True
        self.log(f"{name}: KILL pid {pid}")
        self.ports.kill(pid, signal.SIGKILL)
        return self.wait_gone(pid, 5)

    def proc_command(self, pid):
        r = self.ports.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""

    def proc_cwd(self, pid):
        if self.ports.system == "Linux":
            try:
                return self.ports.files.link_target(f"/proc/{pid}/cwd")
            except OSError:
                return ""
        r = self.ports.run(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith("n"):
                return line[1:]
        return ""

    def proc_start(self, pid) -> str | None:
        """pid's start-time token, or None when no such process exists. A ps that fails any other way (cannot start,
        another exit code, no output for a live pid) raises RuntimeError naming the command and what it returned."""
        # Locale and zone are pinned so registering and checking print the same string; the token is compared as an
        # opaque string (one-second resolution), never parsed.
        cmd = ["ps", "-o", "lstart=", "-p", str(pid)]
        try:
            r = self.ports.run(cmd, capture_output=True, text=True, env={**self.ports.env, "LC_ALL": "C", "TZ": "UTC0"})
        except OSError as ex:
            raise RuntimeError(f"{' '.join(cmd)}: {ex}") from ex
        token = r.stdout.strip()
        if r.returncode == 0 and token:
            return token
        if r.returncode == 1 and not token and self._gone(pid):
            return None
        raise RuntimeError(f"{' '.join(cmd)}: exit {r.returncode}, stdout {token!r}, stderr {r.stderr.strip()!r}")

    def _gone(self, pid) -> bool:
        """True when kill(pid, 0) finds no such process. ps exits 1 both for that and for other errors, so its exit
        alone does not prove absence; a PermissionError means the process exists under another user."""
        try:
            self.ports.kill(int(pid), 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            pass
        return False

    def wait_gone(self, pid, seconds):
        end = self.now() + seconds
        while self.now() < end:
            if not self.alive(pid):
                return True
            self.ports.clock.sleep(0.5)
        return not self.alive(pid)
