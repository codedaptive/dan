"""Whether ccjin proves every check a job submit would run (ccjin_all_proven)."""
import os
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_json import ccjin_json
from zone_tool.ccjin_level import ccjin_level
from zone_tool.ccjin_selector import ccjin_selector
from zone_tool.run_group import test_group


def ccjin_all_proven(root: Path, scope: str | None) -> bool:
    """True when `ccjin status --level <the group's level> <scope, else the lane's zone>` exits 0: every selected
    check is proven on this code, so job submit answers here from receipts, with no job and no guard.
    On a lane whose manifest entry lists jin_checks, its zone is selected by the lane's ids for the level
    (ccjin_selector); a lane listing none is not proven, so the job goes on and zone-tool test refuses it."""
    level = ccjin_level(test_group())
    words = ccjin_selector(os.environ, scope or _zone_dir(), level)
    return words is not None and ccjin_json(root, ["status", "--level", level, *words])["exit"] == 0
