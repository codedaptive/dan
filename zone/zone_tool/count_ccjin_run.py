"""Count a ccjin run against a request worktree's budget of whole runs (count_ccjin_run)."""
from pathlib import Path

from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._key_parts import _key_parts
from zone_tool.guards_write_back import guards_write_back


def count_ccjin_run(root: Path, key: str) -> None:
    """Add one to key's count of whole runs in the guard file, after a ccjin run that ran a check rather than
    answering from receipts (an answer is free). Only in a request worktree (a path holding /wo/ or /requests/), and
    only for a whole run: a `one <DIR>` key whose DIR is a folder, whatever its filter words, since ccjin runs whole
    checks and they narrow nothing. guard_run refuses a key that has used its budget; on a ccjin team it reads the
    count and leaves the counting here."""
    if "/wo/" not in str(root) and "/requests/" not in str(root):
        return
    d = _key_parts(key)[1]
    if d is None or not (root / d).is_dir():
        return
    g = _guards_load_strict(root)
    g["whole"][key] = int(g["whole"].get(key, 0)) + 1
    guards_write_back(root, g)
