"""Plists, loaded jobs and running processes have separate lifetimes."""
from dan.fakes.clock import FakeClock
from dan.model.errors import LaunchdError
from dan.model.jobs import OLD_PREFIX, PREFIX, Job, old_label
from dan.model.queue import ReinstallResult


class FakeLaunchctl:
    def __init__(self, clock: FakeClock, *, retry_s=2.0, timeout=30):
        self.timeout = timeout
        self.unload_delay = 0
        self.clock, self.retry_s = clock, retry_s
        self.plists = {}
        self.loaded = {}
        self.running = {}
        self.refuse_unload = set()
        self._pid = 100

    def install(self, plist):
        job = Job.read(self.plists.get(plist, b""))
        if not job or not job.arguments or job.label in self.loaded:
            self.clock.sleep(self.retry_s)
            return ReinstallResult(False, "launchctl bootstrap failed: invalid or already loaded job")
        self.loaded[job.label] = job
        if job.run_at_load:
            self.kickstart(job.label)
        return ReinstallResult(True)

    def reinstall(self, label, plist):
        if label.startswith(PREFIX + ".") and not self.retire_old_label(label, plist.parent):
            return ReinstallResult(False, f"{old_label(label)} is still loaded after its bootout")
        if not self.unload(label):
            return ReinstallResult(False, f"{label} is still loaded after its bootout")
        return self.install(plist)

    def list_jobs(self):
        return sorted(self.loaded)

    def job_status(self, label):
        if label not in self.loaded:
            return None
        if label in self.running:
            return f"state = running\n\tpid = {self.running[label]}\n"
        return "state = not running\n"

    def kickstart(self, label, restart=False):
        if label not in self.loaded:
            raise LaunchdError(f"Could not find service {label}")
        if restart or label not in self.running:
            self._pid += 1
            self.running[label] = self._pid

    def unload(self, label):
        if label in self.refuse_unload and label in self.loaded:
            return False
        if label not in self.loaded:
            return True

        def finish():
            self.running.pop(label, None)
            self.loaded.pop(label, None)

        self.clock.call_later(self.unload_delay, finish)
        self.clock.advance_until(self.timeout, lambda: label not in self.loaded)
        return label not in self.loaded

    def installed_jobs(self, prefix, agents, program=None):
        return [(job.label, path) for path, data in sorted(self.plists.items())
                if path.parent == agents and path.suffix == ".plist"
                and (job := Job.read(data)) and job.matches(prefix, program)]

    def old_job_installed(self, label, agents):
        old = old_label(label)
        return agents / f"{old}.plist" in self.plists or any(
            name == old for name, _ in self.installed_jobs(OLD_PREFIX, agents))

    def old_job_present(self, label, agents):
        return old_label(label) in self.loaded or self.old_job_installed(label, agents)

    def retire_old_label(self, label, agents):
        old = old_label(label)
        self.plists.pop(agents / f"{old}.plist", None)
        for name, path in self.installed_jobs(OLD_PREFIX, agents):
            if name == old:
                del self.plists[path]
        return self.unload(old)
