"""codeteam_own_files: the paths a v5.5 request folder changed itself, the input to SPEC v5.5 §18's same-request
input rule.

The request's own commits are those in `::@` that no reference commit reaches; the reference commits come from the
request's record (<team>/land/wo/<name>.json). Pure stdlib, importable by path or by name with share/ on sys.path.

It reads jj only: a tree with no .jj entry is refused (None) with no jj call. Under history "mr" a request folder is a
git folder with no .jj and a team on mr runs no jj (S-94), so that is how an mr folder is refused, not read by a
guessed git equivalent. It keys on the folder alone: unlike share/codeteam_jj_widen_folder.py and
codeteam_jj_widen_request.py, it does not read the team's `[land] history`. No mr read is wired here.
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


def codeteam_own_files(tree, record: dict, *, timeout: float | None = None,
                       report: Callable[[str], None] | None = None, run=subprocess.run) -> list[str] | None:
    """The sorted repo-relative paths request folder tree changed itself, by one `jj log` through run.

    None, after passing report a one-line reason when report is given, when the record's bookmark or merge_parents
    is malformed, after a join its zone_boundary (base when zone_boundary is absent) is not a commit id, or tree
    has no .jj; jj is not run then.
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
