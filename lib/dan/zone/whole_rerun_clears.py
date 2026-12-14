"""The commands that clear the whole-run guard after a whole FAIL of a DIR, or [] when the guard does not hold."""
import os
from pathlib import Path

from dan.zone._failed_test_files import _failed_test_files
from dan.zone._key_env import _key_env
from dan.zone._key_groups import _key_groups
from dan.zone._key_parts import _key_parts
from dan.zone.lane_whole_unlocked import lane_whole_unlocked
from dan.zone.storage import is_dir


def _under(p: str, d: str) -> bool:
    """Whether path p (lane_rel_path's spelling) is strictly under DIR d; for d ".", any path inside the root but it."""
    if os.path.isabs(p) or p == ".." or p.startswith("../"):
        return False
    return p != d and (d == "." or p.startswith(d + "/"))


def _key_group(key: str) -> str:
    """The test group a key runs: its test-group= value, else its group= value, else unit."""
    words = key.split()
    for prefix in ("test-group=", "group="):
        value = next((w[len(prefix):] for w in words if w.startswith(prefix)), None)
        if value is not None:
            return value
    return "unit"


def _other_kind(root: Path, p: str, group: str, kinds: bool, *, ports) -> bool:
    """Whether pytest path p (a folder or a .py file) has a named folder kind other than group (a folder's own kind
    counts). In kinds mode an unnamed .py file counts too when group is not unit: there it runs only when its markers
    keep it. Any other path (a script) is never other-kind, since a PYTEST_ARGS=-x run skips scripts and so could not
    stand in for its own run."""
    folder = is_dir(root / p, ports=ports)
    if not folder and not p.endswith(".py"):
        return False
    kind = ports.rules.folder_kind(p + "/x" if folder else p)
    if kind is None:
        return kinds and group != "unit" and not folder
    return kind != group


def whole_rerun_clears(root: Path, key: str, d: str, rec: dict, *, ports) -> list[str]:
    """[] when a whole rerun of key (DIR d) may follow its FAIL record rec; else one clearing command per existing
    path under d that the failure names, sorted, and when one of those paths is of another folder kind than the
    key's group (_other_kind, pytest paths only), one more: a PYTEST_ARGS=-x run of d, last. In kinds mode an
    other-kind path gets no command of its own. The failure lines of the run's whole log and its last lines name
    the paths (_failed_test_files), with its failing_files; when neither holds a failure line, every word of the last
    lines and failing_files that is a path counts. A FAIL that names no existing path under d does not lock, since no
    exact clearing command can be printed for it. The commands carry the key's group words only, no ZONE_TEST_ONE_CMD
    (cmd= is not compared), so they run the session's own ZONE_TEST_ONE_CMD."""
    d = ports.rules.lane_rel_path(d, root)
    files = rec.get("failing_files") or []
    failed = _failed_test_files(root, key, d, rec, ports=ports)
    # lane_whole_unlocked reads the narrower DIRs it accepts from "tail" alone, so "tail" carries the printed paths.
    if failed is None:
        tail = [*(rec.get("tail") or []), *files]
        named = sorted(p for p in ports.rules.lane_tail_paths(tail, root) if _under(p, d) and ports.files.exists(root / p))
        unlock_rec = {**rec, "tail": tail}
    else:
        named = sorted(p for p in failed if _under(p, d) and ports.files.exists(root / p))
        # Only the named paths go in "tail": a pass of a script the failing run passed unlocks nothing. The record's
        # failing_files stay beside them for lane_failures_gone's deleted-files check.
        unlock_rec = {**rec, "tail": named, "failing_files": [*named, *files]}
    if not named or lane_whole_unlocked(root, key, d, unlock_rec, _key_parts, _key_groups, ports=ports):
        return []
    group = _key_group(key)
    kinds = "env:CODETEAM_KINDS_BY_NAME=1" in key.split()
    other = {p for p in named if _other_kind(root, p, group, kinds, ports=ports)}
    # In kinds mode a named other-kind pytest path run alone cannot clear this key's guard: `make zone-test-one` runs
    # such a file in its own kind under another key (zone.mk's own test-one), and a folder ends NO TESTS (the kinds plugin deselects
    # its items); an unnamed one ends NO TESTS unless its markers keep it. So neither gets a narrower command; the -x
    # line below stands in.
    lines = [f"{_key_env(key)}make zone-test-one DIR={p}" for p in named if not (kinds and p in other)]
    # A filtered run of the same DIR in the same group clears the guard too (lane_whole_unlocked accepts a filtered
    # PASS of d). It runs d's pytest legs in this group: in kinds mode _kind_runs leaves a named other-kind file out
    # (--ignore), so the legs do not hold it, and this is the only line printed for an other-kind path; with kinds
    # off the run collects the file, and the repo's own gates decide whether its tests run.
    return lines + [f"{_key_env(key)}make zone-test-one DIR={d} PYTEST_ARGS=-x"] if other else lines
