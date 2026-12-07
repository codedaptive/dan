"""read_request_record: the zone bookmark from a v5.5 request folder's record, `<team>/land/wo/<name>.json`.

The record is written by bin/land_v55/wo_cut_folder.py, re-recorded at each join (cmd_join.py, set_join.py) and
saved again by restamp_set_member.py; this module only reads it. It does not read `zone_boundary` or `merge_parents`:
absorb_range.py reads both for the absorb rule (zone_guard_absorb.py), and share/codeteam_own_files.py reads both for
the own-changes rule, refusing a joined record whose zone_boundary is present but not a commit id, null included: the
guard refuses a writer whose input it cannot read (moot fact 1354fdbe, as fact 22ae5e5e cites it). A
bad record is answered, never raised, because the zone guard lets a command through on its own exceptions other than
a ValueError or RecursionError. Pure stdlib.
"""
import json
import os
import re
from pathlib import Path

_BOOKMARK = re.compile(r"[A-Za-z0-9._/-]+")


def read_request_record(record: Path, root: Path) -> tuple[str | None, str | None]:
    """(the bookmark, None) from a good record of request folder root, else (None, what is wrong with it)."""
    try:
        data = json.loads(record.read_text())
    except OSError as e:
        return None, f"it cannot be read ({e.strerror or e})"
    except (ValueError, RecursionError):
        return None, "it is not JSON"
    if not isinstance(data, dict):
        return None, "it is not a JSON object"
    if "workspace" not in data:
        return None, "it has no `workspace`"
    bookmark, tree = data.get("bookmark"), data.get("tree")
    # A trailing `-` or a `..` would make the bookmark a different revset where codeteam_own_files uses it (`zone/x-`).
    if (not isinstance(bookmark, str) or not _BOOKMARK.fullmatch(bookmark)
            or bookmark.startswith("-") or bookmark.endswith("-") or ".." in bookmark):
        return None, f"its `bookmark` ({bookmark!r}) is not a bookmark name"
    # A NUL in `tree` makes realpath raise ValueError; it is answered here as a tree that is not this folder.
    try:
        here = isinstance(tree, str) and Path(os.path.realpath(os.path.expanduser(tree))) == root
    except ValueError:
        here = False
    if not here:
        return None, f"its `tree` ({tree!r}) is not this folder"
    return bookmark, None
