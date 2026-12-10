"""request_base: the commit a Wuji request folder's own changes are read from (SPEC v5.5 §18.2 (What crosses) and
§18.3 (G1 checks it)).

The request started at its merge-base with the zone branch `zone/<lane>`. Wuji's join rebases the request onto the
zone, so while the zone branch only moves forward its commits stay below the base. When the folder's Wuji record
(wuji-folder.json in its git dir) carries a `base`, the base is the newer of that merge-base and the request's
merge-base with `base`, and two that are not in line refuse (None); so a zone branch moved back below `base` does not
make zone commits count. A `base` that is not a 40-hex string naming a commit, or a record that cannot be read as a
JSON object, refuses (None). Named limit: for a record without `base` the base is the merge-base with the live zone
ref alone, so a zone branch moved back, or a zone rewritten onto a new origin under an open folder, makes zone commits
count.
"""
import json
import re
from pathlib import Path

from zone_guard.config import LANE
from zone_guard.guard_git import guard_git

_COMMIT = re.compile(r"[0-9a-f]{40}")


def _recorded_base(git_dir: Path) -> tuple[bool, str | None]:
    """(usable, base) from the Wuji record in git_dir: (True, None) when the record has no `base` key, (True, the
    commit) for a 40-hex `base`, and (False, None) when the record is unreadable or not a JSON object, or its `base`
    is anything else (null included)."""
    try:
        record = json.loads((git_dir / "wuji-folder.json").read_text())
    except (OSError, ValueError):   # ValueError: bad JSON or not UTF-8
        return False, None
    if not isinstance(record, dict):
        return False, None
    if "base" not in record:
        return True, None
    base = record["base"]
    return (True, base) if isinstance(base, str) and _COMMIT.fullmatch(base) else (False, None)


def request_base(root: Path) -> str | None:
    """The commit root's own changes are read from, or None when a git call exits non-zero, the record or its `base`
    is unusable, or the zone's merge-base and `base`'s are not one above the other."""
    zone_base = guard_git(root, "merge-base", f"refs/heads/zone/{LANE}", "HEAD")
    git_dir = guard_git(root, "rev-parse", "--absolute-git-dir")   # the record wuji_request reads
    if zone_base is None or git_dir is None:
        return None
    usable, recorded = _recorded_base(Path(git_dir.strip()))
    if not usable:
        return None
    if recorded is None:
        return zone_base.strip()
    recorded_base = guard_git(root, "merge-base", recorded, "HEAD")   # fails when `base` names no commit
    if recorded_base is None:
        return None
    # --independent drops the older of two commits in line, so one answer is the higher base; two mean neither holds
    # the other, and no base is safe.
    heads = guard_git(root, "merge-base", "--independent", zone_base.strip(), recorded_base.strip())
    return heads.split()[0] if heads is not None and len(heads.split()) == 1 else None
