"""Whether ccjin proves every check a job submit would run (ccjin_all_proven)."""
import os
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_json import ccjin_json
from zone_tool.ccjin_level import ccjin_level
from zone_tool.env_seconds import env_seconds
from zone_tool.is_zone_target import is_zone_target
from zone_tool.run_group import test_group


def ccjin_all_proven(root: Path, scope: str | None) -> bool:
    """True when the status of the level the group's run of <scope, else the lane's zone> resolves to (ccjin_level)
    selects a check and exits 0: every selected check is proven on this code, so job submit answers here from
    receipts, with no job and no guard. A run that selects no check at that level (for the integration group, at
    neither zone nor integration; a folder zone with no own checks there, folder_zone_checks), an owns lane listing
    no ids for it, or a nameless lane's zone or the repo root (nameless_lane) is not proven, so the job goes on and
    zone-tool test settles it. Nor is a scope that is an existing file, which zone-tool test runs alone
    (ccjin_file_run), nor one that is an existing folder and no zone (is_zone_target), which zone-tool test runs as
    one command check (ccjin_command_run): neither asks ccjin. Each status is bounded by CODETEAM_CCJIN_STATUS_WAIT
    seconds (default 10 when unset, empty or whitespace only): a status that does not answer within it is not
    proven (ccjin_json's broken shape; the status is left running to its own end), so the job is queued and the
    runner settles it (job submit's fallback, when no runner is live)."""
    if scope and (Path(root, scope).is_file()
                  or Path(root, scope).is_dir() and not is_zone_target(os.environ, root, scope)):
        return False
    wait = env_seconds("CODETEAM_CCJIN_STATUS_WAIT", 10)
    resolved = ccjin_level(os.environ, root, scope or _zone_dir(), test_group(),
                           lambda r, w: ccjin_json(r, w, timeout=wait))
    return not isinstance(resolved, int) and bool(resolved[2].get("checks")) and resolved[2]["exit"] == 0
