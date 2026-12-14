"""Plists, loaded jobs and running processes have separate lifetimes."""
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.model.errors import LaunchdError
from dan.model.jobs import OLD_PREFIX, PREFIX, Job, old_label
from dan.model.queue import ReinstallResult
from dan.model.process import Result


class FakeLaunchctl:
    def __init__(self, clock: FakeClock, *, retry_s=2.0, timeout=None):
        self.timeout = timeout
        self.unload_delay = 0
        self.clock, self.retry_s = clock, retry_s
        self.plists = {}
        self.loaded = {}
        self.running = {}
        self.refuse_unload = set()
        self._pid = 100
        self.queue_starts = []
        self.queries = []
        self.stopped = {}
        self.actions = []
        self.bootstrap_errors = []
        self.files = None

    def install(self, plist):
        self.actions.append(("bootstrap", plist))
        if self.bootstrap_errors:
            self.clock.sleep(self.retry_s)
            self.actions.append(("bootstrap", plist))
            if len(self.bootstrap_errors) > 1:
                return ReinstallResult(False, "launchctl bootstrap failed: " + self.bootstrap_errors[-1])
        if self.files and self.files.exists(plist):
            self.plists[plist] = self.files.read_bytes(plist)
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
        self.unload(label, wait_pending=True)
        return self.install(plist)

    def list_jobs(self):
        return sorted(self.loaded)

    def job_status(self, label):
        self.queries.append(label)
        if label not in self.loaded:
            return None
        if label in self.running:
            return f"state = running\n\tpid = {self.running[label]}\n"
        if label in self.stopped:
            state, code = self.stopped[label]
            return f"\tstate = {state}\n\tlast exit code = {code}\n"
        return "state = not running\n"

    def start_queue(self, label, env):
        self.queue_starts.append((label, dict(env)))
        try:
            self.kickstart(label)
        except LaunchdError as error:
            return Result(113, stderr=str(error).encode())
        return Result(0)

    def kickstart(self, label, restart=False):
        if label not in self.loaded:
            raise LaunchdError(f"Could not find service {label}")
        if restart or label not in self.running:
            self._pid += 1
            self.running[label] = self._pid

    def unload(self, label, *, wait_pending=False):
        if not wait_pending:
            return self._bootout(label, self.timeout)
        if not self._bootout(label, None):
            self.clock.advance_until(None, lambda: label not in self.loaded)
        return label not in self.loaded

    def _bootout(self, label, timeout):
        self.actions.extend([("bootout", label), ("print", label)])
        if label in self.refuse_unload and label in self.loaded:
            return False
        if label not in self.loaded:
            return True

        def finish():
            self.running.pop(label, None)
            self.loaded.pop(label, None)
            self.stopped.pop(label, None)

        self.clock.call_later(self.unload_delay, finish)
        self.clock.advance_until(timeout, lambda: label not in self.loaded)
        return label not in self.loaded

    def installed_jobs(self, prefix, agents, program=None):
        if self.files:
            self.plists = {p: self.files.read_bytes(p) for p in self.files.glob(agents, "*.plist")}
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
        if self.files:
            self.files.remove(agents / f"{old}.plist", missing_ok=True)
        self.plists.pop(agents / f"{old}.plist", None)
        for name, path in self.installed_jobs(OLD_PREFIX, agents):
            if name == old:
                if self.files:
                    self.files.remove(path)
                del self.plists[path]
        return self._bootout(old, None)


class LaunchctlCommands:
    """Command boundary for the pre-port land and zone callers.

    A retiring job can remain visible for several prints. Bootstrap failures belong
    to the attempted label. Polling tests can also vary the raw launchctl exits.
    """
    def __init__(self, loaded=None, bootstraps=None, failed_bootouts=()):
        self.service = FakeLaunchctl(FakeClock())
        self.remaining = dict(loaded or {})
        self.service.refuse_unload.update(failed_bootouts)
        self.retries = {name: iter(attempts) for name, attempts in (bootstraps or {}).items()}
        self.events, self.calls, self.prints = [], [], {}
        self.visibility = None
        self.default_print = 113
        self.bootout = 0

    @classmethod
    def for_polling(cls, prints=(), bootstraps=(), default_print=113, bootout=1):
        commands = cls(bootstraps={"*": bootstraps})
        commands.visibility = iter(prints)
        commands.default_print = default_print
        commands.bootout = bootout
        return commands

    def run(self, argv, **kwargs):
        assert argv[0] == "launchctl"
        self.events.append(("run", list(argv)))
        self.calls.append((list(argv), kwargs))
        action = argv[1]
        label = Path(argv[-1]).stem if action == "bootstrap" else argv[-1].rsplit("/", 1)[-1]
        stdout = stderr = ""
        if action == "print":
            self.prints[label] = self.prints.get(label, 0) + 1
            assert self.prints[label] <= 300, "print polling did not stop at the bound"
            if self.visibility is not None:
                rc = next(self.visibility, self.default_print)
            else:
                remaining = self.remaining.get(label, 0)
                self.remaining[label] = max(remaining - 1, 0)
                rc = 0 if remaining else 113
                stdout = "state = running\n" if remaining else ""
        elif action == "bootstrap":
            attempts = self.retries.get(label, self.retries.get("*", iter(())))
            rc, stderr = next(attempts, (0, ""))
        else:
            assert action == "bootout"
            rc = 5 if label in self.service.refuse_unload else self.bootout
            stderr = "bootout failed" if rc else ""
        return SimpleNamespace(returncode=rc, stderr=stderr, stdout=stdout)

    def sleep(self, seconds):
        self.service.clock.sleep(seconds)
        self.events.append(("sleep", seconds))
