"""lane_whole_unlocked: whether zone-tool may run a whole DIR again after that DIR's whole run FAILED.

The FAIL locks the next whole run only when its last lines or failing_files name an existing path under DIR
(whole_rerun_clears, lib/dan/zone/whole_rerun_clears.py, decides that; a FAIL naming none does not lock). It
unlocks when, after the FAIL and in the same groups, any filtered pass of DIR, a pass of a narrower DIR the failure
named, or a whole pass of a wider DIR is recorded; when a later pass in the same test group with matching env:
words runs one of the Cargo targets whole_rerun_clears printed for DIR; or when every test file the failure named (its
failing_files and last lines) is deleted. zone-tool's guard_run (lib/dan/zone/guard_run.py) refuses the rerun
otherwise; its record_hit (record_hit.py) never answers an unlocked rerun from the FAIL.
The narrower DIRs it accepts are read from the record's "tail" only, not its failing_files; whole_rerun_clears passes
failing_files inside "tail". A named tests/<stem>.rs also accepts tests/<stem> as a narrower DIR.
"""
import datetime as dt
import json
from collections.abc import Callable
from pathlib import Path

from dan.zone.cargo_runnable_paths import cargo_runnable_paths
from dan.zone.lane_failures_gone import lane_failures_gone
from dan.zone.record_skipped import record_skipped
from dan.zone.storage import matches
from dan.zone.whole_run_group import whole_run_group


def _targets(nested: dict[str, tuple[str, str]]) -> dict[str, set[str]]:
    targets: dict[str, set[str]] = {}
    for target, filt in nested.values():
        targets.setdefault(target, set()).add(filt)
    return targets


def _env_words(groups: tuple) -> tuple[str, ...]:
    return tuple(word for word in groups if word.startswith("env:"))


def _target_pass(d2: str, filters: list[str], targets: dict[str, set[str]]) -> bool:
    return d2 in targets and (not filters or any(filters == filt.split() for filt in targets[d2]))


def _covers(d: str, d2: str, filters: list[str], named: set[str]) -> bool:
    if d2 == d:
        return bool(filters)
    if d == "." or d2.startswith(d + "/"):
        return d2 in named or (Path(d2).parent.name == "tests" and f"{d2}.rs" in named)
    return not filters and (d2 == "." or d.startswith(d2 + "/"))


def _unlocks(r2: dict, d: str, named: set[str], targets: dict[str, set[str]], since: dt.datetime,
             groups: tuple, root: Path, key_parts: Callable, key_groups: Callable, *, ports) -> bool:
    """Whether a later PASS covers DIR d's failures. A printed Cargo target must match the test group
    and env: words; other passes must match all group words."""
    _, d2, f2 = key_parts(r2.get("key") or "")
    if not d2 or r2.get("result") != "PASS" or dt.datetime.fromisoformat(r2["time"]) <= since:
        return False
    if record_skipped(r2) > 0:
        return False
    d2 = ports.rules.lane_rel_path(d2, root)
    groups2 = key_groups(r2.get("key") or "")
    if (_target_pass(d2, f2, targets)
            and whole_run_group(groups2) == whole_run_group(groups)
            and _env_words(groups2) == _env_words(groups)):
        return True
    return groups2 == groups and _covers(d, d2, f2, named)


def lane_whole_unlocked(root: Path, key: str, d: str, rec: dict, key_parts: Callable, key_groups: Callable, *, ports) -> bool:
    """Whether a whole run of key (DIR d) may follow its FAIL record rec, judged from the records under root.
    key_parts and key_groups are zone-tool's (lib/dan/zone/_key_parts.py, _key_groups.py) readers of a key's (kind, DIR, filters) and its group words."""
    tail = rec.get("tail") or []
    if lane_failures_gone(tail, rec.get("failing_files") or [], root, ports=ports):
        return True
    since = dt.datetime.fromisoformat(rec["time"])
    d, named, groups = ports.rules.lane_rel_path(d, root), ports.rules.lane_tail_paths(tail, root), key_groups(key)
    _, nested = cargo_runnable_paths(root, d, named, group=whole_run_group(groups), ports=ports)
    targets = _targets(nested)
    for p in matches(root, ".test-record-*.json", ports=ports):
        try:
            r2 = json.loads(ports.files.read_text(p))
        except (OSError, ValueError):
            continue
        if _unlocks(r2, d, named, targets, since, groups, root, key_parts, key_groups, ports=ports):
            return True
    return False
