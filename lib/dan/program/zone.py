"""Wire this checkout's zone commands, the land reader and the review hook."""
import glob
import os
import platform
import resource
import secrets
import shutil
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.paths.wuji import GIT, ccwuji_binary
from dan.zone.ports import Ports, zone_environment

ROOT = Path(__file__).resolve().parents[3]
# The fallback runs under -P without putting repository paths on its children's PYTHONPATH.
FALLBACK = """import sys
root = sys.argv[1]
sys.path[:0] = [root + '/lib', root + '/share']
from dan.program.zone import zone_ports
from dan.zone.run_here import fallback_child
sys.exit(fallback_child(sys.argv[2], sys.argv[3], sys.argv[4:], ports=zone_ports()))
"""


def zone_ports():
    if str(ROOT / "share") not in sys.path:
        sys.path.append(str(ROOT / "share"))
    from dan.adapters.cpu import rusage_cpu
    from dan.buildq.process_table import process_table, tree_cpu
    from dan.program.zone_rules import ZoneRules
    from dan.adapters.ccjin import Ccjin
    from dan.adapters.clock import SystemClock
    from dan.adapters.files import LocalFiles
    from dan.adapters.git import GitAdapter
    from dan.adapters.launchd import Launchctl
    from dan.adapters.proc import ProcAdapter
    from dan.adapters.wuji import Wuji

    env = zone_environment(os.environ, os.path.expanduser)
    files = LocalFiles()
    proc = ProcAdapter(cpu_reader=rusage_cpu)
    clock = SystemClock()
    return Ports(
        files, clock, proc, GitAdapter(proc, files, env=env), GitAdapter(proc, files, env=env, executable=GIT),
        Ccjin(proc, env.get("ZONE_CCJIN", "").strip() or "ccjin"),
        Wuji(proc, files, clock, binary=ccwuji_binary(files.expanduser), env=env),
        Launchctl(proc, files, clock), ZoneRules(files), lambda pid: tree_cpu(pid, process_table(proc), sample=proc.cpu_seconds),
        env, Path.cwd(), ROOT, Path.home(),
        os.getuid(), os.getpid(), os.cpu_count(), platform.system(),
        lambda: os.getloadavg()[0], lambda: resource.getrusage(resource.RUSAGE_CHILDREN),
        os.path.expanduser, shutil.which, lambda root, pattern: glob.glob(pattern, root_dir=root),
        secrets.token_hex, FALLBACK,
    )


def land_zone():
    """Bind the three operations used by land's exec-loaded sections."""
    from dan.zone.plan import plan_tests
    from dan.zone.review_findings import review_findings
    from dan.zone.scope_dirs import scope_dirs

    ports = zone_ports()
    return SimpleNamespace(_test_one_plan=partial(plan_tests, ports=ports),
                           review_findings=partial(review_findings, ports=ports),
                           scope_dirs=partial(scope_dirs, ports=ports))
