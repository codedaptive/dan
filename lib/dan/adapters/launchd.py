"""Manage jobs in the caller's GUI domain. Bootout completes asynchronously."""
from __future__ import annotations

import os
from typing import TYPE_CHECKING

from dan.model.errors import FileError, LaunchdError, ProcessError
from dan.model.jobs import OLD_PREFIX, PREFIX, Job, old_label
from dan.model.queue import ReinstallResult

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files
    from dan.ports.proc import Proc


class Launchctl:
    def __init__(self, proc: Proc, files: Files, clock: Clock, uid=None, *, poll_s=0.2, retry_s=2.0, timeout=None):
        self.proc, self.files, self.clock = proc, files, clock
        if not 0 < poll_s < float("inf") or (timeout is not None and not poll_s <= timeout < float("inf")):
            raise LaunchdError("invalid poll interval or unload timeout")
        self.timeout = timeout
        self.domain = f"gui/{os.getuid() if uid is None else uid}"
        self.poll_s = poll_s
        self.retry_s = retry_s

    def _run(self, *args):
        try:
            return self.proc.run(["launchctl", *args])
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

    def start_queue(self, label, env):
        """The queue client reports launchctl's raw exit and diagnostic to the submitter."""
        return self.proc.run(["/bin/launchctl", "kickstart", f"{self.domain}/{label}"],
                             cwd="/", new_session=True, env=env)

    def kickstart(self, label, restart=False):
        result = self._run("kickstart", *(["-k"] if restart else []), f"{self.domain}/{label}")
        if result.returncode:
            raise LaunchdError((result.error_text() or result.text()).strip())

    def wait_for_bootout(self, target, timeout=None):
        # Only a standalone unload can opt into a bound. Installation waits for launchd.
        deadline = None if timeout is None else self.clock.monotonic() + timeout
        while not self._run("print", target).returncode:
            delay = self.poll_s
            if deadline is not None:
                delay = min(delay, deadline - self.clock.monotonic())
                if delay <= 0:
                    return False
            self.clock.sleep(delay)
        return True

    def unload(self, label, *, wait_pending=False):
        if self._run("bootout", f"{self.domain}/{label}").returncode and not wait_pending:
            return self.job_status(label) is None
        return self.wait_for_bootout(f"{self.domain}/{label}", None if wait_pending else self.timeout)

    def bootstrap(self, domain, plist):
        for attempt in range(2):
            if attempt:
                self.clock.sleep(self.retry_s)
            result = self._run("bootstrap", domain, str(plist))
            if not result.returncode:
                return None
        return result.error_text().strip()

    def install(self, plist):
        error = self.bootstrap(self.domain, plist)
        return ReinstallResult(True) if error is None else ReinstallResult(False, f"launchctl bootstrap failed: {error}")

    def reinstall(self, label, plist):
        if label.startswith(PREFIX + ".") and not self.retire_old_label(label, plist.parent):
            return ReinstallResult(False, f"{old_label(label)} is still loaded after its bootout")
        self.unload(label, wait_pending=True)
        return self.install(plist)

    def installed_jobs(self, prefix, agents, program=None):
        jobs = []
        try:
            names = self.files.list_folder(agents)
        except FileError:
            return jobs
        for name in sorted(names):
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
            return self.wait_for_bootout(f"{self.domain}/{old}")
        return self.job_status(old) is None
