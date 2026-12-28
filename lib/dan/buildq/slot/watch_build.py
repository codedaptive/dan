"""watch_build: runs a gated xcodebuild as this process's child, copies its output through, and ends it when it hangs:
no output and the tree's CPU under the threshold dan.timefmt.hang sets, for the silence limit. Its caller ends the process
(run_tool.py, or xcodebuild_watch.py for a call that holds no slot job)."""
import contextlib
import signal
from pathlib import Path
from typing import Optional

from dan.buildq.process_table import process_table
from dan.buildq.slot.ps_guard import PsGuard
from dan.buildq.slot.output_copy import OutputCopy
from dan.buildq.slot.silence_limit import silence_limit
from dan.model.errors import ProcessError
from dan.paths.queue import queue_path

KILL_AFTER = 10.0


def _end_hung(ports, child: int, args: list[str], copy: OutputCopy, silent: float, reason: str) -> int:
    scheme = args[args.index("-scheme") + 1] if "-scheme" in args[:-1] else "(no scheme)"
    line = (f"FAILED: {scheme}: xcodebuild printed nothing for {silent / 60:.1f} min ({reason}); "
            f"last output: {copy.last or 'none'}")
    ports.report(("" if copy.err_at_line_start else "\n") + line)
    try:
        tree = ports.proc.descendants(child)
    except ProcessError as error:
        ports.report(f"buildq: watch_build descendants: pid {child}: {' '.join(str(error).split())}")
        tree = []
    try:
        ports.proc.kill_tree(child, signal.SIGTERM)
    except ProcessError as error:
        ports.report(f"buildq: watch_build kill_tree: pid {child}: {' '.join(str(error).split())}")
        with contextlib.suppress(ProcessError):
            ports.proc.signal(child, signal.SIGTERM)
    deadline = ports.clock.monotonic() + KILL_AFTER
    while (ports.proc.pid_alive(child) or any(map(ports.proc.pid_alive, tree))) and ports.clock.monotonic() < deadline:
        copy.pump(0.1)
    if ports.proc.pid_alive(child):
        ports.proc.signal(child, signal.SIGKILL)
    for pid in filter(ports.proc.pid_alive, tree):
        with contextlib.suppress(ProcessError):
            ports.proc.signal(pid, signal.SIGKILL)
    ports.proc.wait(child, timeout=0)
    return 124


def watch_build(ports, signals, tool: str, args: list[str], log: Optional[Path] = None) -> int:
    """Runs tool with args as a child in this process group (stdin inherited, so a terminal's Ctrl-C reaches it
    directly), passing on the signals this process gets (ForwardSignals), and returns its raw return code (minus the
    signal number when a signal killed it), or 124 after ending it for a hang."""
    child = ports.proc.start_job([tool, *args], watch=True)
    try:
        signals.started(child)
        limit = silence_limit(ports.env)
        start = ports.clock.monotonic()
        watch = ports.rules.watch(limit, ports.rules.settings(ports.env)[1], start)
        copy = OutputCopy(ports, child, watch, log=log)
        poll, next_sample = min(1.0, limit / 4), start
        guard = PsGuard(ports.proc, ports.files,
                        queue_path(ports.env, ports.expand, lambda: ports.root) / "ps-survivor-slot.pid")
        while (code := ports.proc.wait(child, timeout=0)) is None:
            copy.pump(max(0.0, signals.next_due(next_sample) - ports.clock.monotonic()))
            t = ports.clock.monotonic()
            signals.pass_on(t)
            if t < next_sample:
                continue
            watch.sample(t, ports.rules.tree_cpu(child, process_table(guard), sample=ports.proc.cpu_seconds))
            next_sample = t + poll
            if reason := watch.hung(t):
                return _end_hung(ports, child, args, copy, t - watch.last_output, reason)
        copy.drain()
        return code
    finally:
        ports.proc.close_output(child)
