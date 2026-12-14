"""Runner, watchdog and Xcode program wiring. Only the watch needs this in the slot client."""
import os
import sys
from functools import partial
from pathlib import Path

if sys.version_info < (3, 11):
    # tomllib needs Python 3.11+, and the system python3 is 3.9. Re-run under the first 3.11+
    # found, before the runner lock is taken (the lock belongs to the process that keeps running).
    import shutil as _sh
    import subprocess
    for _cand in ("/opt/homebrew/bin/python3", "python3.14", "python3.13", "python3.12", "python3.11",
                  "/usr/local/bin/python3"):
        _exe = _sh.which(_cand) or (_cand if Path(_cand).is_file() else None)
        if _exe and os.path.realpath(_exe) != os.path.realpath(sys.executable):
            _ok = subprocess.run([_exe, "-c", "import sys; sys.exit(sys.version_info < (3, 11))"]).returncode == 0
            if _ok:
                os.execv(_exe, [_exe, sys.argv[0], *sys.argv[1:]])
    sys.exit(f"{Path(sys.argv[0]).name} needs Python 3.11+, and none was found")

from dan.adapters.cpu import rusage_cpu
from dan.buildq.rules import queue_rules
from buildq.slot.wiring import LocalSlot
from dan.adapters.launchd import Launchctl
from dan.adapters.panes import TerminalPanes
from dan.buildq.dependencies import Ports
from dan.model.errors import InstallFailed


def local_ports(root):
    base = LocalSlot(root, cpu_reader=rusage_cpu)
    launchd: Launchctl = base.launchd
    panes = TerminalPanes(base.proc, base.files, base.clock, "codeteam", herdr="/opt/homebrew/bin/herdr",
                          tmux="tmux", socket="codeteam", env=base.env, directory=root,
                          use_terminal=False, launchd=launchd)
    return Ports(files=base.files, clock=base.clock, proc=base.proc, launchd=launchd, git=base.git,
                 rules=queue_rules(), root=root, home=base.home, cwd=base.cwd, env=base.env,
                 pid=base.pid, uid=base.uid, python=base.python, ticket_suffix=base.ticket_suffix,
                 expand=base.expand, report=base.report, panes=panes, cores=os.cpu_count() or 8,
                 priority=os.getpriority(os.PRIO_PROCESS, 0), emit=partial(print, flush=True))


def install_service(install, ports):
    try:
        print(install(ports))
    except InstallFailed as error:
        print(error, file=sys.stderr)
        sys.exit(1)
