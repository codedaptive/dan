"""Launchd bindings for the text-mode land and Herdr command runners."""
import subprocess

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.adapters.launchd import Launchctl
from dan.model.process import Result


class _LaunchCommands(ProcAdapter):
    """Land and Herdr inherit stdin and use text-mode launchctl diagnostics."""

    def __init__(self, capture):
        super().__init__()
        self.capture = capture

    def run(self, argv, **options):
        if options:
            return super().run(argv, **options)
        result = self.capture(argv, capture_output=True, text=True)
        return Result(result.returncode, (result.stdout or "").encode(), (result.stderr or "").encode())


def launchctl(uid=None, *, run=None, sleep=None, poll_s=0.2, retry_s=2.0):
    clock = SystemClock()
    if sleep is not None:
        clock.sleep = sleep
    return Launchctl(_LaunchCommands(run or subprocess.run), LocalFiles(), clock, uid,
                     poll_s=poll_s, retry_s=retry_s)
