"""The commands that clear the whole-run guard after a whole FAIL of a DIR, or [] when the guard does not hold."""
import os
from pathlib import Path

from lane_rel_path import lane_rel_path
from lane_tail_paths import lane_tail_paths
from lane_whole_unlocked import lane_whole_unlocked
from zone_tool._key_env import _key_env
from zone_tool._key_groups import _key_groups
from zone_tool._key_parts import _key_parts


def _under(p: str, d: str) -> bool:
    """Whether path p (lane_rel_path's spelling) is strictly under DIR d; for d ".", any path inside the root but it."""
    if os.path.isabs(p) or p == ".." or p.startswith("../"):
        return False
    return p != d and (d == "." or p.startswith(d + "/"))


def whole_rerun_clears(root: Path, key: str, d: str, rec: dict) -> list[str]:
    """[] when a whole rerun of key (DIR d) may follow its FAIL record rec; else one clearing command per existing
    path under d that the failure's last lines or failing_files name, sorted. A FAIL that names no existing path
    under d does not lock, since no exact clearing command can be printed for it."""
    d = lane_rel_path(d, root)
    tail = [*(rec.get("tail") or []), *(rec.get("failing_files") or [])]
    named = sorted(p for p in lane_tail_paths(tail, root) if _under(p, d) and (root / p).exists())
    # lane_whole_unlocked reads the narrower DIRs it accepts from "tail" alone; failing_files go in too so a pass
    # of a printed DIR unlocks (lane_failures_gone already counts them, so twice is harmless).
    if not named or lane_whole_unlocked(root, key, d, {**rec, "tail": tail}, _key_parts, _key_groups):
        return []
    return [f"{_key_env(key)}make zone-test-one DIR={p}" for p in named]
