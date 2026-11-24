"""read_request_record: the zone bookmark and zone boundary from a v5.5 request folder's record,
`<team>/land/wo/<name>.json`.

The record is written by bin/land_v55/wo_cut_folder.py (and its zone_boundary re-recorded by cmd_join.py and
set_join.py) and only read here. A bad record is answered, never raised, because the zone guard lets a command through
on its own exceptions. Pure stdlib.
"""
import json
import os
import re
from pathlib import Path

_BOOKMARK = re.compile(r"[A-Za-z0-9._/-]+")
_COMMIT = re.compile(r"[0-9a-f]{40}")


def read_request_record(record: Path, root: Path) -> tuple[str | None, str | None, str | None]:
    """(the bookmark, the zone boundary, None) from a good record of request folder root, else (None, None, what is
    wrong with it). The zone boundary is the record's `zone_boundary` commit id, or None when the field is absent or
    not a 40-hex commit id; a malformed one reads as absent, so it never makes a record bad."""
    try:
        data = json.loads(record.read_text())
    except OSError as e:
        return None, None, f"it cannot be read ({e.strerror or e})"
    except ValueError:
        return None, None, "it is not JSON"
    if not isinstance(data, dict):
        return None, None, "it is not a JSON object"
    if "workspace" not in data:
        return None, None, "it has no `workspace`"
    bookmark, tree, boundary = data.get("bookmark"), data.get("tree"), data.get("zone_boundary")
    # A trailing `-` or a `..` would make `<bookmark>..@` a different revset (`zone/x-..@`).
    if (not isinstance(bookmark, str) or not _BOOKMARK.fullmatch(bookmark)
            or bookmark.startswith("-") or bookmark.endswith("-") or ".." in bookmark):
        return None, None, f"its `bookmark` ({bookmark!r}) is not a bookmark name"
    if not isinstance(tree, str) or Path(os.path.realpath(tree)) != root:
        return None, None, f"its `tree` ({tree!r}) is not this folder"
    return bookmark, boundary if isinstance(boundary, str) and _COMMIT.fullmatch(boundary) else None, None
