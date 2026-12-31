"""Runner, watchdog and Xcode program wiring. Only the watch needs this in the slot client."""
import os
import platform
import sys
from functools import cached_property, partial
from pathlib import Path

from dan.program.interpreter import require_python
require_python(sys.argv[0], f"{Path(sys.argv[0]).name} needs Python 3.11+, and none was found")

from dan.adapters.ccjin import Ccjin
from dan.buildq.runner.constants import DEFAULT_CORES
from dan.buildq.runner.job_jin import JobJin
from dan.adapters.cpu import rusage_cpu
from dan.buildq.rules import queue_rules
from buildq.slot.wiring import LocalSlot
from dan.adapters.panes import TerminalPanes


class LocalQueue(LocalSlot):
    """The watch, installer and runner share a slot, each opening only its own services."""

    def __init__(self, root):
        super().__init__(root, cpu_reader=rusage_cpu)
        self.emit = partial(print, flush=True)

    @cached_property
    def host(self):
        return platform.node()

    @cached_property
    def cores(self):
        return os.cpu_count() or DEFAULT_CORES

    @cached_property
    def priority(self):
        return os.getpriority(os.PRIO_PROCESS, 0)

    @cached_property
    def rules(self):
        return queue_rules()

    @cached_property
    def jin(self) -> JobJin:
        return JobJin(self, lambda binary, sync: Ccjin(self.proc, binary, sync=sync))

    @cached_property
    def panes(self):
        return TerminalPanes(self.proc, self.files, self.clock, "codeteam", herdr="/opt/homebrew/bin/herdr",
                             tmux="tmux", socket="codeteam", env=self.env, directory=self.root,
                             use_terminal=False, launchd=self.launchd)
