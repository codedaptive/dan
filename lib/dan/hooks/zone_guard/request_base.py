"""request_base: the commit a Wuji request folder's own changes are read from (SPEC v5.5 §18.2 (What crosses) and
§18.3 (G1 checks it)).

The request started at its merge-base with the zone branch `zone/<lane>`. Wuji's join rebases the request onto the
zone, so while the zone branch only moves forward its commits stay below the base. When the folder's Wuji record
(found through the folder's `.git` file) carries a `base`, the base is the newer of that merge-base and the request's
merge-base with `base`, and two that are not in line refuse (None); so a zone branch moved back below `base` does not
make zone commits count. A missing record, or one that shared's dan.paths.read_folder_record cannot read or refuses
for any reason, not only its `base`, refuses (None), and so does a `base` that names no commit. A record that
cannot be read or is refused is also a WujiFault (wuji_kind), which staff_refusal and shell_writes_record refuse before
the write or the Bash call runs (SPEC v5.5 §8). Named limit: for a record without
`base` the base is the merge-base with the live zone ref alone, so a zone branch moved back, or a zone rewritten onto a
new origin under an open folder, makes zone commits count.
"""
from pathlib import Path

from dan.model.errors import WujiRecordFault
from dan.paths.read_folder_record import read_folder_record


def _recorded_base(ctx, root: Path) -> tuple[bool, str | None]:
    """(usable, base) from the Wuji record read_folder_record finds through root's `.git` file: (True, None) when the
    record has no `base` key, (True, the commit) for a 40-hex `base`, and (False, None) when there is no record, or it
    cannot be read or is refused for any reason."""
    try:
        found = read_folder_record(ctx.ports.files, root)
    except WujiRecordFault:
        return False, None
    if found is None:
        return False, None
    return True, found[1].base


def request_base(ctx, root: Path) -> str | None:
    """The commit root's own changes are read from, or None when a git call exits non-zero, the record or its `base`
    is unusable (a missing record included), or the zone's merge-base and `base`'s are not one above the other."""
    from dan.model.errors import GitError
    git, repo = ctx.ports.guarded, str(root)
    try:
        zone_base, = git.merge_bases(repo, f"refs/heads/zone/{ctx.LANE}", "HEAD")
        usable, recorded = _recorded_base(ctx, root)
        if not usable or recorded is None:
            return zone_base if usable else None
        recorded_base, = git.merge_bases(repo, recorded, "HEAD")
        heads = git.independent(repo, (zone_base, recorded_base))
        return heads[0] if len(heads) == 1 else None
    except (GitError, ValueError):
        return None
