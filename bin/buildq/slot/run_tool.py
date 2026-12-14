"""run_tool.py <job file> [--watch] <tool> [args]: the entry codeteam-slot execs for a gated call once its slot job
file is written. It keeps the job's pid, and its command line keeps the tool's path, so ps shows the tool. It runs the
tool as its child (with --watch, a gated xcodebuild, under watch_build), records how the tool ended in the job file and
then ends the same way."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import time

BIN = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BIN.parent / "share"))
sys.path.insert(0, str(BIN.parent / "lib"))
sys.path.insert(0, str(BIN))

from buildq.slot.exit_like_tool import exit_like_tool  # noqa: E402
from buildq.slot.forward_signals import ForwardSignals  # noqa: E402
from buildq.slot.record_exit import record_exit  # noqa: E402

POLL = 0.5  # seconds between checks for a due INT or QUIT while the tool runs


def _run(tool: str, args: list[str]) -> int:
    """The tool's raw return code (minus the signal number when a signal killed it); stdin, stdout and stderr are
    inherited."""
    signals = ForwardSignals()
    child = subprocess.Popen([tool, *args])
    signals.started(child)
    while True:
        t = time.monotonic()
        signals.pass_on(t)
        try:
            return child.wait(timeout=max(0.0, signals.next_due(t + POLL) - t))
        except subprocess.TimeoutExpired:
            pass


job_file, rest = Path(sys.argv[1]), sys.argv[2:]
watch = rest[0] == "--watch"
tool, *args = rest[1:] if watch else rest
if watch:
    # Imported only here: the watch needs share's codeteam_hang, which needs Python 3.10, and a gated cargo or swift
    # runs under whatever python3 runs codeteam-slot (macOS's own /usr/bin/python3 is 3.9).
    from buildq.slot.watch_build import watch_build
    code = watch_build(tool, args)
else:
    code = _run(tool, args)
record_exit(job_file, code)
exit_like_tool(code)
