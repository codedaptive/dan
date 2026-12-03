"""The exit of `zone-tool job submit --wait` for a job its wait has ended."""
from collections.abc import Mapping

from zone_tool.ccjin_exit import NO_CHECKS
from zone_tool.jin_team import jin_team

_BROKEN = 3


def submit_exit(code: int, job: Mapping, environ: Mapping[str, str]) -> int:
    """code is wait_job's: 0 done, 3 broken, 4 still waiting. A done job gives 0 when its exit was 0, else 1. A broken
    job gives 3, except on a ccjin team (jin_team(environ)) when its exit is NO_CHECKS: that is returned, so a caller
    reading the exit itself, such as the landing tool's zone-test steps, records the step as skipped
    (SPEC-build-job-exit §3 item 4). Any other code is returned as it is."""
    if code == _BROKEN and job.get("exit") == NO_CHECKS and jin_team(environ):
        return NO_CHECKS
    return code or (0 if job.get("exit") == 0 else 1)
