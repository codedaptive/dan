"""absorb_range: the revset a v5.5 request folder's `jj absorb --into` must name, from its land/wo record (S-21).

The range starts at the record's `zone_boundary`: `<zone_boundary>..@`. A set member's record also holds
`merge_parents`; merge_parents[0] is the zone commit or the request's own last commit, and the rest are the
partners, whose commits the range leaves out: `(<zone_boundary>|<partner>...)..@`. Pure stdlib; bad data is
answered, never raised, because the zone guard lets a command through on its own exceptions.
"""
import re

_COMMIT = re.compile(r"[0-9a-f]{40}")


def _is_commit(value: object) -> bool:
    return isinstance(value, str) and _COMMIT.fullmatch(value) is not None


def absorb_range(data: object) -> tuple[str | None, str | None]:
    """(the range, None) from a record's data, else (None, what is wrong with it)."""
    if not isinstance(data, dict):
        return None, "it is not a JSON object"
    boundary = data.get("zone_boundary")
    if not _is_commit(boundary):
        return None, f"its `zone_boundary` ({boundary!r}) is not a commit id"
    if "merge_parents" not in data:
        return f"{boundary}..@", None
    parents = data["merge_parents"]
    if not isinstance(parents, list) or not parents or not all(_is_commit(p) for p in parents):
        return None, f"its `merge_parents` ({parents!r}) is not a list of commit ids"
    partners = parents[1:]
    if not partners:
        return f"{boundary}..@", None
    return f"({'|'.join([boundary, *partners])})..@", None
