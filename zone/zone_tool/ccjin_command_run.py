"""A given command run as one ccjin command check (ccjin_command_run)."""
import os
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_exit import NO_VERDICT
from zone_tool.ccjin_run_printed import ccjin_run_printed

# make zone-test-one's narrowing variables, in the order their words go into a command check's argv.
NARROWING = ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")


def ccjin_command_run(root: Path, cmd: list[str], call: Callable[[Path, list[str]], dict]) -> tuple[int, bool]:
    """(rc, made) for cmd run as one command check: `ccjin run -- env CODETEAM_CCJIN_INNER=1
    PYTHONDONTWRITEBYTECODE=1 [<NAME>=<value> ...] <cmd>` (ccjin_run_printed), with no status call. The flag rides in
    argv, so the test-one inside takes its own run (cmd_test_one) whatever environment ccjin passes on, and never
    starts ccjin again. Each narrowing variable (NARROWING) with a non-blank value rides in argv too, stripped: ccjin
    keys a command check's receipt on its argv, so a narrowed run and the full run of the same command get receipts
    of their own, and a full run is never answered from a narrowed one. rc: exit 0 is 0, 1 is 1, any other exit
    NO_VERDICT; made: the check ran (`"answered": false`)."""
    answer = ccjin_run_printed(
        root, ["--", "env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1", *narrowing_words(), *cmd], call)
    return {0: 0, 1: 1}.get(answer.get("exit"), NO_VERDICT), any(not c.get("answered") for c in answer.get("checks", []))


def narrowing_words() -> list[str]:
    """`<NAME>=<value>` for each NARROWING variable whose value (stripped) is not blank, in NARROWING's order; [] when
    the run is not narrowed."""
    return [f"{name}={value}" for name in NARROWING if (value := os.environ.get(name, "").strip())]
