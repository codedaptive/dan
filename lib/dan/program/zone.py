"""Wire this checkout's zone commands, the land reader and the review hook."""
import glob
import os
import platform
import secrets
import shutil
from functools import cached_property, partial
from pathlib import Path
from types import SimpleNamespace

from dan.paths.wuji import GIT
from dan.program.local_git import LocalGit
from dan.zone.ports import ZoneContext, zone_environment

ROOT = Path(__file__).resolve().parents[3]


class LocalZone(LocalGit, ZoneContext):
    @cached_property
    def cpu_reader(self):
        from dan.adapters.cpu import rusage_cpu
        return rusage_cpu

    @cached_property
    def git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env)

    @cached_property
    def wuji_git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, executable=GIT)

    @cached_property
    def jin(self):
        from dan.adapters.ccjin import Ccjin
        return Ccjin(self.proc, str(ROOT / "bin/ccjin"))

    def tree_cpu(self, pid):
        from dan.buildq.process_table import process_table, tree_cpu
        return tree_cpu(pid, process_table(self.proc), sample=self.proc.cpu_seconds)

    def read_table(self) -> dict[int, tuple[int, float]]:
        from dan.buildq.process_table import process_table
        return process_table(self.proc)


def _child_rusage():
    import resource
    return resource.getrusage(resource.RUSAGE_CHILDREN)


def _load_average() -> float | None:
    return os.getloadavg()[0] if hasattr(os, "getloadavg") else None


def zone_ports():
    from dan.program.zone_rules import ZoneRules
    from dan.adapters.clock import SystemClock
    from dan.adapters.files import LocalFiles

    env = zone_environment(os.environ, os.path.expanduser)
    files = LocalFiles()
    return LocalZone(
        files, SystemClock(), ZoneRules(files),
        env, Path.cwd(), ROOT, Path.home(),
        getattr(os, "getuid", lambda: None)(), os.getpid(), os.cpu_count(), platform.system(),
        _load_average, _child_rusage,
        os.path.expanduser, shutil.which, lambda root, pattern: glob.glob(pattern, root_dir=root),
        secrets.token_hex, str(ROOT / "bin/zone-fallback"),
    )


def land_zone():
    from dan.zone.plan_legs import plan_legs
    from dan.zone.real_rel import real_rel
    from dan.zone.review_findings import review_findings
    from dan.zone.root_plan import root_plan
    from dan.zone.scope_dirs import scope_dirs

    ports = zone_ports()
    return SimpleNamespace(plan_legs=partial(plan_legs, ports=ports),
                           real_rel=partial(real_rel, ports=ports),
                           review_findings=partial(review_findings, ports=ports),
                           root_plan=partial(root_plan, ports=ports),
                           scope_dirs=partial(scope_dirs, ports=ports))
