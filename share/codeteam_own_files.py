"""codeteam_own_files: the paths a v5.5 request folder changed itself, the input to SPEC v5.5 §18's same-request
input rule.

The request's own commits are those in `::@` that no reference commit reaches; the reference commits come from the
request's record (<team>/land/wo/<name>.json). Pure stdlib, importable by path or by name with share/ on sys.path.

It reads jj only. A history "mr" request folder is a git folder with no .jj, a team on mr runs no jj (S-94), and the
record's references are jj's, so such a folder is refused (None) rather than read by calling jj or by a guessed git
equivalent; an mr read (`mr status --json` reports what a request changed) is not wired here.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import re
import subprocess

_COMMIT = re.compile(r"[0-9a-f]{40}")
# The bookmark goes into a revset, so only a plain bookmark name may pass: no operators, no leading or trailing "-"
# (read as a revset operator), no ".." (a range).
_BOOKMARK = re.compile(r"[A-Za-z0-9._/-]+")
# Each commit's diff is against its auto-merged parents, so a merge commit lists only what was added inside it and
# the partner side of a merge never shows in its files.
_FILES = 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'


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
        return [record["bookmark"], *parents]
    # After a join the bookmark is moved to the request's last commit (bin/land_v55/set_join.py), so it cannot bound
    # the request. zone_boundary is land's own boundary: written as base at cut and moved under the ZIT lock when a
    # join rebases onto a moved zone (bin/land_v55/zone_boundary.py), so commits other requests landed beneath are
    # not counted as own; base is the fallback for a record without it. merge_parents[1:] are partner zones, never
    # own; merge_parents[0] is left out: it is the request's own last commit, or the zone commit that start covers.
    start = next((record[key] for key in ("zone_boundary", "base") if _is_commit(record.get(key))), None)
    if start is None:
        return "joined record has neither zone_boundary nor base as a commit id"
    return [start, *parents[1:]]


def codeteam_own_files(tree, record: dict, *, timeout: float | None = None,
                       report: Callable[[str], None] | None = None, run=subprocess.run) -> list[str] | None:
    """The sorted repo-relative paths request folder tree changed itself, by one `jj log` through run.

    None, after passing report a one-line reason when report is given, when the record's bookmark, merge_parents,
    or (after a join) zone_boundary and base cannot bound the request, or tree has no .jj; jj is not run then.
    None, with jj's exit code and first stderr line passed to report when given, when jj log exits non-zero. Raises
    OSError when jj cannot start, and subprocess.TimeoutExpired when it runs past timeout (None: no bound); a caller
    holding an agent's tool call, such as a pretool hook, passes a timeout.
    """
    references = _references(record)
    if isinstance(references, str):
        reason = references
    elif not (Path(tree) / ".jj").exists():
        reason = f"{tree} has no .jj: not a jj request folder"
    else:
        reason = None
    if reason is not None:
        if report is not None:
            report(reason)
        return None
    # Not a range `jj diff -r '(R)..@'`: across a partner merge it errors "Cannot diff revsets with gaps" or counts
    # the partner's commits as own. jj log snapshots the working copy first, so an own edit not yet committed counts.
    # jj prints paths relative to its cwd, not to -R, so it runs in the tree to print repo-relative ones.
    log = run(["jj", "log", "-R", str(tree), "--no-graph", "-r", f"::@ ~ ::({'|'.join(references)})", "-T", _FILES],
              cwd=tree, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
    if log.returncode != 0:
        if report is not None:
            report(f"jj log exited {log.returncode}: {(log.stderr.splitlines() or [''])[0]}")
        return None
    return sorted({line for line in log.stdout.splitlines() if line})
