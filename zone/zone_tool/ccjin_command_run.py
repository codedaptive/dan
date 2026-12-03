"""A given command run as one ccjin command check (ccjin_command_run)."""
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_exit import NO_VERDICT
from zone_tool.ccjin_run_printed import ccjin_run_printed


def ccjin_command_run(root: Path, cmd: list[str], call: Callable[[Path, list[str]], dict]) -> tuple[int, bool]:
    """(rc, made) for cmd run as one command check: `ccjin run -- env CODETEAM_CCJIN_INNER=1
    PYTHONDONTWRITEBYTECODE=1 <cmd>` (ccjin_run_printed), with no status call. The flag rides in argv, so the
    test-one inside takes its own run (cmd_test_one) whatever environment ccjin passes on, and never starts ccjin
    again. rc: exit 0 is 0, 1 is 1, any other exit NO_VERDICT; made: the check ran (`"answered": false`)."""
    answer = ccjin_run_printed(root, ["--", "env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1", *cmd], call)
    return {0: 0, 1: 1}.get(answer.get("exit"), NO_VERDICT), any(not c.get("answered") for c in answer.get("checks", []))
