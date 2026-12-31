"""Wire this checkout's zone commands, the land reader and the review hook."""
import glob
import os
import platform
import resource
import secrets
import shutil
from functools import cached_property, partial
from pathlib import Path
from types import SimpleNamespace

from dan.paths.wuji import GIT, ccwuji_binary
from dan.program.local_git import LocalGit
from dan.zone.ports import ZoneContext, zone_environment

ROOT = Path(__file__).resolve().parents[3]


class LocalZone(LocalGit, ZoneContext):
    @cached_property
    def cpu_reader(self):
        from dan.adapters.cpu import rusage_cpu
        return rusage_cpu

    @cached_property
    def wuji_git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, executable=GIT)

    @cached_property
    def guarded_git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, guarded=True)

    @cached_property
    def jin(self):
        from dan.adapters.ccjin import Ccjin
        from dan.adapters.ting_sync import TingSync
        batch = TingSync(self.proc, operation_id=self.nonce(16))
        return Ccjin(self.proc, str(ROOT / "bin/ccjin"), sync=batch, slot=True)

    @cached_property
    def wuji(self):
        from dan.adapters.wuji import Wuji
        from dan.paths.fault_log import fault_log_path
        from dan.zone.wait_bound import wait_bound
        return Wuji(self.proc, self.files, self.clock, binary=ccwuji_binary(self.files.expanduser), env=self.env,
                    bound=wait_bound(self.env, files=self.files),
                    fault_log=fault_log_path(self.files.expanduser("~")))

    def request_changes(self, root: Path) -> list[str] | None:
        from dan.hooks.zone_guard.git_changes import git_changes
        ctx = _request_context(self, root)
        return None if ctx is None else git_changes(ctx, root)

    def request_base(self, root: Path) -> str | None:
        from dan.hooks.zone_guard.request_base import request_base
        ctx = _request_context(self, root)
        return None if ctx is None else request_base(ctx, root)

    def tree_cpu(self, pid):
        from dan.buildq.process_table import process_table, tree_cpu
        return tree_cpu(pid, process_table(self.proc), sample=self.proc.cpu_seconds)

    def job_pid_alive(self, job):
        from dan.model.job_alive import job_alive
        return job_alive(job, self.proc.pid_alive)

    def held_ticket(self, env):
        from dan.buildq.slot.held_ticket import held_ticket
        return held_ticket(SimpleNamespace(env=env, expand=self.expand, root=self.root, files=self.files,
                                           proc=self.proc, pid=self.pid, clock=self.clock))

    def build_jobs(self, job: dict | None) -> int:
        from dan.buildq.runner.build_jobs import build_jobs
        return build_jobs(self, self.queue, job, self.cpu_count or 8)

    def zit_lock(self, root: Path) -> tuple[str, Path] | None:
        from dan.hooks.zone_guard.wuji_kind import wuji_kind
        from dan.model.errors import JjError
        from dan.model.history import ZIT_LOCK_PREFIX
        from dan.program.wujiflow import workflow
        record = wuji_kind(SimpleNamespace(ports=SimpleNamespace(files=self.files)), root)
        if record is None or not isinstance(record[1], str) or not record[1]:
            if record is not None and record[0] == "zone":
                raise JjError(f"{root} is a zone folder whose Wuji record names no zone; nothing removed")
            return None
        zone = record[1]
        flow = workflow(files=self.files, proc=self.proc, clock=self.clock)
        return zone, flow.zone_file(str(root), ZIT_LOCK_PREFIX, f"zone/{zone}", ".lock")


def _request_context(zone, root):
    from dan.hooks.zone_guard.wuji_kind import wuji_kind
    ctx = SimpleNamespace(ports=SimpleNamespace(guarded=zone.guarded_git, files=zone.files))
    record = wuji_kind(ctx, root)
    if record is None or record[0] != "request" or not isinstance(record[1], str) or not record[1]:
        return None
    ctx.LANE = record[1]
    return ctx


def zone_ports():
    from dan.program.zone_rules import ZoneRules
    from dan.adapters.clock import SystemClock
    from dan.adapters.files import LocalFiles

    env = zone_environment(os.environ, os.path.expanduser)
    files = LocalFiles()
    return LocalZone(
        files, SystemClock(), ZoneRules(files),
        env, Path.cwd(), ROOT, Path.home(),
        os.getuid(), os.getpid(), os.cpu_count(), platform.system(),
        lambda: os.getloadavg()[0], lambda: resource.getrusage(resource.RUSAGE_CHILDREN),
        os.path.expanduser, shutil.which, lambda root, pattern: glob.glob(pattern, root_dir=root),
        secrets.token_hex, str(ROOT / "bin/zone-fallback"), platform.node(),
    )


def land_zone():
    """Bind the three operations used by landing."""
    from dan.zone.plan import plan_tests
    from dan.zone.review_findings import review_findings
    from dan.zone.scope_dirs import scope_dirs

    ports = zone_ports()
    return SimpleNamespace(_test_one_plan=partial(plan_tests, ports=ports),
                           review_findings=partial(review_findings, ports=ports),
                           scope_dirs=partial(scope_dirs, ports=ports))
