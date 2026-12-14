"""Whether ccjin proves every check a job submit would run (ccjin_all_proven)."""
from functools import partial
from pathlib import Path

from dan.zone._zone_dir import _zone_dir
from dan.zone.ccjin_json import ccjin_json
from dan.zone.ccjin_level import ccjin_level
from dan.zone.is_zone_target import is_zone_target
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir, is_file


def ccjin_all_proven(root: Path, scope: str | None, *, ports) -> bool:
    """True when the status of the level the group's run of <scope, else the lane's zone> resolves to (ccjin_level)
    selects a check and exits 0: every selected check is proven on this code, so job submit answers here from
    receipts, with no job and no guard. A run that selects no check at that level (for the integration group, at
    neither zone nor integration; a folder zone with no own checks there, folder_zone_checks), an owns lane listing
    no ids for it, or a nameless lane's zone or the repo root (nameless_lane) is not proven, so the job goes on and
    zone-tool test settles it. Nor is a scope that is an existing file, which zone-tool test runs alone
    (ccjin_file_run), nor one that is an existing folder and no zone (is_zone_target), which zone-tool test runs as
    one command check (ccjin_command_run): neither asks ccjin. Each status runs to its end."""
    if scope and (is_file(Path(root, scope), ports=ports)
                  or is_dir(Path(root, scope), ports=ports) and not is_zone_target(ports.env, root, scope, ports=ports)):
        return False
    resolved = ccjin_level(ports.env, root, scope or _zone_dir(ports=ports), test_group(ports.env), partial(ccjin_json, ports=ports), ports=ports)
    return not isinstance(resolved, int) and bool(resolved[2].get("checks")) and resolved[2]["exit"] == 0
