#!/usr/bin/env python3
"""Run `<ccwuji> snapshot --actor codeteam-zone-guard` in the working folder; log a failure to the guard's log.

Started detached by zone_guard.ccwuji_snapshot from the Stop or SubagentStop hook, so nobody reads its exit or
output: a non-zero exit, or a binary that cannot start, is written through zone_guard.log as one
`ccwuji_snapshot_failed` line in zone_guard.config's LOG (~/.claude/audit/hook-events.log),
with the last non-empty stderr line, else the last non-empty stdout line.
Usage: ccwuji-snapshot-run.py <ccwuji binary>
"""
import os
from pathlib import Path
import subprocess
import sys

# The zone_guard package sits beside this file; put it first on the path, as running zone-guard.py from here does.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from zone_guard.log import log  # noqa: E402 - needs the path above


def _run(ccwuji: str) -> None:
    try:
        done = subprocess.run([ccwuji, "snapshot", "--actor", "codeteam-zone-guard"],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    except OSError as e:
        log("ccwuji_snapshot_failed", f"cannot start in {os.getcwd()}: {e}")
        return
    if done.returncode:
        # The binary prints a refusal on stdout, so stdout's last line stands in when stderr has none.
        lines = [line for out in (done.stdout, done.stderr) for line in out.splitlines() if line.strip()]
        last = lines[-1] if lines else ""
        log("ccwuji_snapshot_failed", f"{done.returncode} in {os.getcwd()}: {last}")


if __name__ == "__main__":
    _run(sys.argv[1])
