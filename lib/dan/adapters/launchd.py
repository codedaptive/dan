"""Manage jobs in the caller's GUI domain. Bootout completes asynchronously."""
import os

from dan.model.errors import FileError, LaunchdError, ProcessError
from dan.model.jobs import OLD_PREFIX, PREFIX, Job, old_label
from dan.model.queue import ReinstallResult
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.proc import Proc


class Launchctl:
    def __init__(self, proc: Proc, files: Files, clock: Clock, uid=None, *, poll_s=0.2, retry_s=2.0, timeout=30):
        self.proc, self.files, self.clock = proc, files, clock
        if not 0 < poll_s <= timeout < float("inf"):
            raise LaunchdError("expected a positive poll interval and a finite deadline")
        self.timeout = timeout
        self.domain = f"gui/{os.getuid() if uid is None else uid}"
        self.poll_s = poll_s
        self.retry_s = retry_s

    def _run(self, *args, timeout=None):
        try:
            return self.proc.run(["launchctl", *args], timeout=self.timeout if timeout is None else timeout)
        except ProcessError as exc:
            raise LaunchdError(str(exc)) from exc

    def job_status(self, label):
        result = self._run("print", f"{self.domain}/{label}")
        return None if result.returncode else result.text()

    def list_jobs(self):
        result = self._run("list")
        if result.returncode:
            raise LaunchdError(f"launchctl list: exit {result.returncode} {result.error_text().strip()}")
        return sorted(line.split(maxsplit=2)[2] for line in result.text().splitlines()[1:] if line.strip())

    def kickstart(self, label, restart=False):
        result = self._run("kickstart", *(["-k"] if restart else []), f"{self.domain}/{label}")
        if result.returncode:
            raise LaunchdError((result.error_text() or result.text()).strip())

    def _wait(self, label):
        deadline = self.clock.monotonic() + self.timeout
        while (remaining := deadline - self.clock.monotonic()) > 0:
            if self._run("print", f"{self.domain}/{label}", timeout=remaining).returncode:
                return True
            self.clock.sleep(max(0, min(self.poll_s, deadline - self.clock.monotonic())))
        return False

    def unload(self, label):
        if self._run("bootout", f"{self.domain}/{label}").returncode:
            return self.job_status(label) is None
        return self._wait(label)

    def install(self, plist):
        for attempt in range(2):
            if attempt:
                self.clock.sleep(self.retry_s)
            result = self._run("bootstrap", self.domain, str(plist))
            if not result.returncode:
                return ReinstallResult(True)
        return ReinstallResult(False, f"launchctl bootstrap failed: {result.error_text().strip()}")

    def reinstall(self, label, plist):
        if label.startswith(PREFIX + ".") and not self.retire_old_label(label, plist.parent):
            return ReinstallResult(False, f"{old_label(label)} is still loaded after its bootout")
        self._run("bootout", f"{self.domain}/{label}")
        if not self._wait(label):
            return ReinstallResult(False, f"{label} is still loaded after its bootout")
        return self.install(plist)

    def installed_jobs(self, prefix, agents, program=None):
        jobs = []
        try:
            names = self.files.list_folder(agents)
        except FileError:
            return jobs
        for name in names:
            if not name.endswith(".plist"):
                continue
            path = agents / name
            try:
                job = Job.read(self.files.read_bytes(path))
            except FileError:
                continue
            if job and job.matches(prefix, program):
                jobs.append((job.label, path))
        return jobs

    def old_job_installed(self, label, agents):
        old = old_label(label)
        return self.files.exists(agents / f"{old}.plist") or any(
            name == old for name, _ in self.installed_jobs(OLD_PREFIX, agents))

    def old_job_present(self, label, agents):
        return self.old_job_installed(label, agents) or self.job_status(old_label(label)) is not None

    def retire_old_label(self, label, agents):
        old = old_label(label)
        booted = not self._run("bootout", f"{self.domain}/{old}").returncode
        try:
            self.files.remove(agents / f"{old}.plist", missing_ok=True)
            for name, path in self.installed_jobs(OLD_PREFIX, agents):
                if name == old:
                    self.files.remove(path, missing_ok=True)
        except FileError as exc:
            raise LaunchdError(str(exc)) from exc
        if booted:
            return self._wait(old)
        return self.job_status(old) is None
