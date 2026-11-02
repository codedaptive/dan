"""Run a command under a hard wall-clock cap (spec "Calling the models": Claude Code retries a proxy error up to
301 times instead of failing, so every run needs a cap).

The command starts in a new session, so it leads its own process group; at the cap the whole group gets SIGTERM,
then SIGKILL after the grace period. Children and grandchildren that stay in the group go with it.
"""
from __future__ import annotations

import os
import signal
import subprocess
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class CapResult:
    # "normal": exited by itself with code 0; "error": exited by itself non-zero; "timeout": the cap killed it.
    # Only "normal" counts as a run (spec Rules).
    status: str
    returncode: int
    elapsed_s: float


def _signal_group(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except ProcessLookupError:
        pass


def run_capped(argv, cap_s: float, *, cwd=None, env=None, grace_s: float = 5.0,
               stdout=None, stderr=None) -> CapResult:
    """Run argv with a cap of cap_s seconds; see CapResult for the status values."""
    t0 = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    # With start_new_session the child is the group leader, so its pid is the group id.
    pgid = proc.pid
    try:
        rc = proc.wait(timeout=cap_s)
    except subprocess.TimeoutExpired:
        _signal_group(pgid, signal.SIGTERM)
        try:
            proc.wait(timeout=grace_s)
        except subprocess.TimeoutExpired:
            pass
        # SIGKILL the group even when the leader left on TERM: a child that ignored TERM is still in it.
        _signal_group(pgid, signal.SIGKILL)
        rc = proc.wait()
        return CapResult("timeout", rc, time.monotonic() - t0)
    # The leader exited by itself; anything it left running in its group is still bounded by this run.
    _signal_group(pgid, signal.SIGKILL)
    return CapResult("normal" if rc == 0 else "error", rc, time.monotonic() - t0)
