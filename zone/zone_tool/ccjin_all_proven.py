"""Whether ccjin proves every check a job submit would run (ccjin_all_proven)."""
import os
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_json import ccjin_json
from zone_tool.ccjin_level import ccjin_level
from zone_tool.run_group import test_group


def ccjin_all_proven(root: Path, scope: str | None) -> bool:
    """True when the status of the level the group's run of <scope, else the lane's zone> resolves to (ccjin_level)
    exits 0 and selects a check: every selected check is proven on this code, so job submit answers here from
    receipts, with no job and no guard. A run that selects no check at that level (for the integration group, at
    neither zone nor integration), an owns lane listing no ids for it, or a nameless lane's zone or the repo root
    (nameless_lane) is not proven, so the job goes on and zone-tool test settles it."""
    resolved = ccjin_level(os.environ, root, scope or _zone_dir(), test_group(), ccjin_json)
    return not isinstance(resolved, int) and resolved[2]["exit"] == 0 and bool(resolved[2].get("checks"))
