"""Report an empty test plan when a filter or an inner Jin run requires a test."""
import os

from codeteam_run_planned import NO_RUN
from zone_tool.ccjin_command_run import narrowing_words


def narrowed_no_run(runs: list, target: str) -> int | None:
    if runs:
        return None
    if narrowing_words():
        print(f"test-one: {target}: the filter selected no test", flush=True)
        return NO_RUN
    if os.environ.get("CODETEAM_CCJIN_INNER") == "1":
        print(f"test-one: {target}: no test, and the folder is no zone", flush=True)
        return NO_RUN
    return None
