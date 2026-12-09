"""codeteam_own_files: the paths a v5.5 request folder changed itself, the input to SPEC v5.5 §18's same-request
input rule, kept for its callers (share/claude-hooks/zone_guard/own_changes.py, bin/land_v55/session/own_files.py,
codeteam_jj_widen_state.py).

The reference commits that bound the request come from the request's record (<team>/land/wo/<name>.json) and are
checked here. Pure stdlib, importable by path or by name with share/ on sys.path.

It reads no tree: every tree answers None. Its callers read a ccwuji request folder another way (the zone guard's
generated_write uses zone_guard/git_changes.py there and calls own_changes only for a .jj folder), so a git read here
would be a second, new reader for a case no caller sends; none is guessed.
"""
from __future__ import annotations

from collections.abc import Callable
import re

_COMMIT = re.compile(r"[0-9a-f]{40}")
# Only a plain bookmark name may pass: no operators, no leading or trailing "-" (read as a revision operator), no
# ".." (a range).
_BOOKMARK = re.compile(r"[A-Za-z0-9._/-]+")


def _is_commit(value: object) -> bool:
    return isinstance(value, str) and _COMMIT.fullmatch(value) is not None


def _bookmark_ok(value: object) -> bool:
    return (isinstance(value, str) and _BOOKMARK.fullmatch(value) is not None
            and not value.startswith("-") and not value.endswith("-") and ".." not in value)


def _references(record: dict) -> list[str] | str:
    """The commits the request's own commits sit on, or a one-line reason the record cannot give them."""
    if not _bookmark_ok(record.get("bookmark")):
        return f"bookmark {record.get('bookmark')!r} is not a plain bookmark name"
    parents = record.get("merge_parents", [])
    if "merge_parents" in record and not (isinstance(parents, list) and parents and all(map(_is_commit, parents))):
        return "merge_parents is not a non-empty list of commit ids"
    if "joined" not in record:
        # merge_parents[0] stays beside the bookmark: the zone commit can be rewritten under the folder
        # (bin/land_v55/restamp_set_member.py), and leaving it out would count zone files as own. It costs nothing
        # when the bookmark already reaches it.
        return [record["bookmark"], *parents]
    # After a join that leaves the request on the partner merge (status "joined" in bin/land_v55/set_join.py),
    # the bookmark is moved to the request's last commit, so it cannot bound the request.
    # zone_boundary is land's boundary: written as base at cut; at each join bin/land_v55/zone_boundary.py moves it to
    # the zone commit for a request never joined (no "joined" in its record), and for one joined before keeps the
    # recorded one when the zone commit is one of the request's own commits, or when the request has own commits and
    # every one is already on the zone, and moves it to the zone commit otherwise (a request with no own commits
    # included). Using the record's boundary as land does counts the commits land counts as own, plus the working copy;
    # base stands in only when zone_boundary is absent.
    # merge_parents[1:] are partner zones, never own; merge_parents[0] is left out: on a joined record it is the
    # request's own last commit or the zone commit (bin/land_v55/set_join.py), and the boundary bounds the request.
    key = "zone_boundary" if "zone_boundary" in record else "base"
    if not _is_commit(record.get(key)):
        return f"joined record's {key} {record.get(key)!r} is not a commit id"
    return [record[key], *parents[1:]]


def codeteam_own_files(tree, record: dict, *, report: Callable[[str], None] | None = None,
                       run=None) -> list[str] | None:
    """None for every tree, after passing report a one-line reason when report is given: the record's own fault when
    its bookmark or merge_parents is malformed, or after a join its zone_boundary (base when zone_boundary is absent)
    is not a commit id; else that no tree is read. No process starts; run is not used."""
    references = _references(record)
    if report is not None:
        report(references if isinstance(references, str) else f"{tree}: own files are not read here")
    return None
