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
    path under d that the failure's last lines name, sorted. Those paths are the narrower DIRs whose pass
    lane_whole_unlocked accepts, so a FAIL that names none locks nothing: no run could ever clear it."""
    d = lane_rel_path(d, root)
    named = sorted(p for p in lane_tail_paths(rec.get("tail") or [], root) if _under(p, d) and (root / p).exists())
    if not named or lane_whole_unlocked(root, key, d, rec, _key_parts, _key_groups):
        return []
    return [f"{_key_env(key)}make zone-test-one DIR={p}" for p in named]
