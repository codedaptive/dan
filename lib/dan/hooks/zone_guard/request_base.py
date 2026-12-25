"""request_base: the commit a Wuji request folder's own changes are read from (SPEC v5.5 §18.2 (What crosses) and
§18.3 (G1 checks it)).

The request started at its merge-base with the zone branch `zone/<lane>`. Wuji's join rebases the request onto the
zone, so while the zone branch only moves forward its commits stay below the base. When the folder's Wuji record
(wuji-folder.json in its git dir) carries a `base`, the base is the newer of that merge-base and the request's
merge-base with `base`, and two that are not in line refuse (None); so a zone branch moved back below `base` does not
make zone commits count. A `base` that is not a 40-hex string naming a commit, or a record that cannot be read as a
JSON object, refuses (None). A record that cannot be read is also a WujiFault (wuji_kind), which staff_refusal and
shell_writes_record refuse before the write or the Bash call runs (SPEC v5.5 §8). Named limit: for a record without
`base` the base is the merge-base with the live zone ref alone, so a zone branch moved back, or a zone rewritten onto a
new origin under an open folder, makes zone commits count.
"""
import json
import re
from pathlib import Path

from dan.hooks.zone_guard.wuji_kind import RECORD_NAME

_COMMIT = re.compile(r"[0-9a-f]{40}")


def _recorded_base(ctx, git_dir: Path) -> tuple[bool, str | None]:
    """(usable, base) from the Wuji record in git_dir: (True, None) when the record has no `base` key, (True, the
    commit) for a 40-hex `base`, and (False, None) when the record is unreadable or not a JSON object, or its `base`
    is anything else (null included)."""
    try:
        record = json.loads(ctx.ports.files.read_text(git_dir / RECORD_NAME))
    except (OSError, ValueError):
        return False, None
    if not isinstance(record, dict):
        return False, None
    if "base" not in record:
        return True, None
    base = record["base"]
    return (True, base) if isinstance(base, str) and _COMMIT.fullmatch(base) else (False, None)


def request_base(ctx, root: Path) -> str | None:
    """The commit root's own changes are read from, or None when a git call exits non-zero, the record or its `base`
    is unusable, or the zone's merge-base and `base`'s are not one above the other."""
    from dan.model.errors import GitError
    git, repo = ctx.ports.guarded, str(root)
    try:
        zone_base, = git.merge_bases(repo, f"refs/heads/zone/{ctx.LANE}", "HEAD")
        usable, recorded = _recorded_base(ctx, Path(git.git_dir(repo)))
        if not usable or recorded is None:
            return zone_base if usable else None
        recorded_base, = git.merge_bases(repo, recorded, "HEAD")
        heads = git.independent(repo, (zone_base, recorded_base))
        return heads[0] if len(heads) == 1 else None
    except (GitError, ValueError):
        return None
