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
_PATHSPEC_ENV = {"GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS"}


class LocalZone(LocalGit, ZoneContext):
    @cached_property
    def cpu_reader(self):
        from dan.adapters.cpu import rusage_cpu
        return rusage_cpu

    @cached_property
    def git(self):
        """Git with no inherited pathspec mode, so a caller's pathspec magic is always read."""
        from dan.adapters.git import GitAdapter
        env = {name: value for name, value in self.env.items() if name not in _PATHSPEC_ENV}
        return GitAdapter(self.proc, self.files, env=env)

    @cached_property
    def wuji_git(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, executable=GIT)

    @cached_property
    def jin(self):
        from dan.adapters.ccjin import Ccjin
        return Ccjin(self.proc, str(ROOT / "bin/ccjin"))

    @cached_property
    def wuji(self):
        from dan.adapters.wuji import Wuji
        return Wuji(self.proc, self.files, self.clock, binary=ccwuji_binary(self.files.expanduser), env=self.env)

    def tree_cpu(self, pid):
        from dan.buildq.process_table import process_table, tree_cpu
        return tree_cpu(pid, process_table(self.proc), sample=self.proc.cpu_seconds)

    def read_table(self) -> dict[int, tuple[int, float]]:
        from dan.buildq.process_table import process_table
        return process_table(self.proc)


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
        secrets.token_hex, str(ROOT / "bin/zone-fallback"),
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
