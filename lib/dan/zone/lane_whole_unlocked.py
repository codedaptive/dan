"""lane_whole_unlocked: whether zone-tool may run a whole DIR again after that DIR's whole run FAILED.

The FAIL locks the next whole run only when its last lines or failing_files name an existing path under DIR
(whole_rerun_clears, lib/dan/zone/whole_rerun_clears.py, decides that; a FAIL naming none does not lock). It
unlocks when, after the FAIL and in the same groups, any filtered pass of DIR, a pass of a narrower DIR the failure
named, or a whole pass of a wider DIR is recorded, or when every test file the failure named (its
failing_files and last lines) is deleted. zone-tool's guard_run (lib/dan/zone/guard_run.py) refuses the rerun
otherwise; its record_hit (record_hit.py) never answers an unlocked rerun from the FAIL.
The narrower DIRs it accepts are read from the record's "tail" only, not its failing_files; whole_rerun_clears passes
failing_files inside "tail".
"""
import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path

from dan.zone.lane_failures_gone import lane_failures_gone
from dan.zone.storage import matches


def _unlocks(r2: dict, d: str, named: set[str], since: dt.datetime, groups: tuple, root: Path,
             key_parts: Callable, key_groups: Callable, *, ports) -> bool:
    """Whether record r2 is a later PASS in the same groups that covers the failing tests of DIR d."""
    _, d2, f2 = key_parts(r2.get("key") or "")
    if not d2 or r2.get("result") != "PASS" or key_groups(r2.get("key") or "") != groups \
            or dt.datetime.fromisoformat(r2["time"]) <= since:
        return False
    d2 = ports.rules.lane_rel_path(d2, root)
    # S-38: a filtered pass of DIR; a pass of a narrower DIR the failing run named (one test file: Q-23.1,
    # codegraph's Makefile refuses filters), as a whole word of its last lines, not a substring ('zone' is not
    # 'bin/zone-tool'); or a whole pass of a wider DIR. Paths compare in lane_rel_path's spelling.
    narrower = d2 != d and (d == "." or d2.startswith(d + "/")) and d2 in named
    wider = not f2 and d2 != d and (d2 == "." or d.startswith(d2 + "/"))
    return bool(d2 == d and f2) or narrower or wider


def lane_whole_unlocked(root: Path, key: str, d: str, rec: dict, key_parts: Callable, key_groups: Callable, *, ports) -> bool:
    """Whether a whole run of key (DIR d) may follow its FAIL record rec, judged from the records under root.
    key_parts and key_groups are zone-tool's (lib/dan/zone/_key_parts.py, _key_groups.py) readers of a key's (kind, DIR, filters) and its group words."""
    tail = rec.get("tail") or []
    if lane_failures_gone(tail, rec.get("failing_files") or [], root, ports=ports):
        return True
    since = dt.datetime.fromisoformat(rec["time"])
    d, named, groups = ports.rules.lane_rel_path(d, root), ports.rules.lane_tail_paths(tail, root), key_groups(key)
    for p in matches(root, ".test-record-*.json", ports=ports):
        try:
            r2 = json.loads(ports.files.read_text(p))
        except (OSError, ValueError):
            continue
        if _unlocks(r2, d, named, since, groups, root, key_parts, key_groups, ports=ports):
            return True
    return False
