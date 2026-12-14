"""Herdr.ensure_server, bound in Herdr's class body (herdr/herdr.py)."""
import fcntl
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Resolve share locally so importing herdr does not load bin/codeteam through codeteam2.program.
if (share := str(Path(__file__).resolve().parents[3] / "share")) not in sys.path:
    sys.path.insert(0, share)
import codeteam_launchd
from codeteam_runner_jobs import OLD_LABEL_PREFIX

from .constants import HERDR_BIN
from dan.model.errors import HerdrError
from .launchd_label import launchd_label

# Outside LaunchAgents so these plists are not automatically loaded at login.
LAUNCHD_DIR = Path.home() / ".local/state/codeteam2/launchd"


def ensure_server(self, logfile: str | None = None) -> bool:
    if self.server_running():
        return False
    # Hold the directory at 0700: each plist holds the caller's environment (tokens included).
    LAUNCHD_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(LAUNCHD_DIR, 0o700)
    label = launchd_label(self.session)
    # Cron's ensure-loop and the loop must not boot out each other's starting server.
    # Keep the lock through the readiness poll; closing it releases it even on an error.
    with (LAUNCHD_DIR / f"{label}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if self.server_running():
            return False
        domain = f"gui/{os.getuid()}"
        target = f"{domain}/{label}"
        # The capture: a job with a pid is starting or running; the readiness poll below waits for it.
        if _job_pid(target) is None:
            # The recheck: the job may have started in the meantime (outside this lock: launchd, or a hand),
            # and a bootout now would stop a process this call never identified, so it is left alone.
            if (pid := _job_pid(target)) is not None:
                self.log(f"herdr: {target} started between checks, unknown owner: {pid}; not booted out")
                raise HerdrError("server_start", f"{target} has a process, unknown owner: {pid}; not booted out")
            # A job without a pid can remain after exit; request bootout and wait until it has unloaded before
            # bootstrap, with no cap (SPEC-time-limits §1.1, §3.2).
            subprocess.run(["launchctl", "bootout", target], capture_output=True, text=True)
            while not codeteam_launchd.wait_for_bootout(target):
                pass
            _retire_old_job(self, domain)
            env = self._env()
            # The server may be started from cron (a bare PATH): give it Homebrew's and ~/.local/bin, where
            # claude lives, so herdr finds the agents' binaries for its own integration checks.
            env["PATH"] = f"/opt/homebrew/bin:{os.path.expanduser('~/.local/bin')}:" + env.get("PATH", "/usr/bin:/bin")
            # Start as a launchd job to avoid inheriting the caller's observed throttling.
            # RunAtLoad starts it at bootstrap: the plist lives outside LaunchAgents.
            # No KeepAlive: server stop stays a stop; cron's ensure-loop handles restarting.
            plist = LAUNCHD_DIR / f"{label}.plist"
            # The environment needs 0600; atomic publication keeps launchd from reading a partial plist.
            fd, temporary = tempfile.mkstemp(dir=LAUNCHD_DIR, prefix=label, suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as stream:
                    # The caller's cwd may be deleted; Herdr has no team directory, so use home.
                    plistlib.dump({
                        "Label": label,
                        "ProgramArguments": [HERDR_BIN, "server", "--session", self.session],
                        "EnvironmentVariables": env,
                        "StandardInPath": "/dev/null",
                        "StandardOutPath": logfile or "/dev/null",
                        "StandardErrorPath": logfile or "/dev/null",
                        "WorkingDirectory": str(Path.home()),
                        "RunAtLoad": True,
                        # launchd's default class (no ProcessType, or Standard) runs a job and everything it
                        # starts at priority 20 with late timers; Interactive runs it like an app. Measured on
                        # this Mac, 2026-11-09: a 5 ms sleep took 18 ms under Standard and 6 ms under Interactive,
                        # and herdr's interface, unusable all afternoon, answered at once after the change.
                        "ProcessType": "Interactive",
                    }, stream)
                os.replace(temporary, plist)
            finally:
                Path(temporary).unlink(missing_ok=True)
            if (err := codeteam_launchd.bootstrap(domain, str(plist))) is not None:
                raise HerdrError("server_start", err)
        for _ in range(50):
            time.sleep(0.2)
            if self.server_running():
                return True
        raise HerdrError("server_start", f"herdr server --session {self.session} did not come up")


def _retire_old_job(self, domain: str) -> None:
    """Remove the session's job under the old label prefix before the new one starts (SPEC-launchd-labels §3.1).

    Raises HerdrError when the old job has a process, or is still loaded after a failed bootout (§3.2).
    """
    old_label = launchd_label(self.session, OLD_LABEL_PREFIX)
    old_target = f"{domain}/{old_label}"
    # Only a job with no process is booted out (SPEC-gortex-additions §3, herdr item 6):
    # a running one has an unknown owner.
    if (pid := _job_pid(old_target)) is not None:
        self.log(f"herdr: {old_target} has a process, unknown owner: {pid}; not booted out")
        raise HerdrError("server_start", f"{old_target} has a process, unknown owner: {pid}; not booted out")
    still_loaded = False
    if subprocess.run(["launchctl", "bootout", old_target], capture_output=True, text=True).returncode == 0:
        while not codeteam_launchd.wait_for_bootout(old_target):
            pass
    else:
        # A failed bootout is checked once: the job counts as not loaded only when print finds none
        # (SPEC-launchd-labels §3.2).
        printed = subprocess.run(["launchctl", "print", old_target], capture_output=True, text=True)
        still_loaded = printed.returncode == 0
    # The old .lock stays: an old-code loop may hold it until its restart, and an empty lock file is harmless.
    (LAUNCHD_DIR / f"{old_label}.plist").unlink(missing_ok=True)
    if still_loaded:
        message = f"{old_target} is still loaded after a failed bootout; {launchd_label(self.session)} not installed"
        self.log(f"herdr: {message}")
        raise HerdrError("server_start", message)


def _job_pid(target: str) -> str | None:
    """The pid `launchctl print` shows for target's job, or None when the job has no process."""
    job = subprocess.run(["launchctl", "print", target], capture_output=True, text=True)
    match = re.search(r"^\s*pid\s*=\s*(\d+)\s*$", job.stdout, re.MULTILINE)
    return match.group(1) if match else None
