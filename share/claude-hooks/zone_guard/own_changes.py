"""own_changes: the paths a v5.5 request folder changed itself (SPEC v5.5 §18's same-request input rule).

The request's own commits are those in `::@` that no reference commit reaches. The references come from the record,
<team>/land/wo/<name>.json (written by bin/land_v55/wo_cut_folder.py, set_join.py and cmd_join.py): the partner
commits a set member is merged with (merge_parents[1:]), plus where the request's own commits start. Before a join
that is the zone bookmark and merge_parents[0]. After one it is `zone_boundary`, the zone commit land re-records under
the ZIT lock at each join, so zone commits a rebase slid under the request stay out; a record without it gives the cut
commit `base`, because a join moves the bookmark and set_join makes merge_parents[0] the request's last commit. The
cut-time zone_boundary is not used before a join: the bookmark still excludes a zone the folder was rebased onto by
hand.
"""
import json
import re
import subprocess
from pathlib import Path

from read_request_record import read_request_record
from zone_guard.config import TEAM_ROOT

_COMMIT = re.compile(r"[0-9a-f]{40}")
_JJ_SECONDS = 10   # a pretool hook holds the agent's tool call while jj runs, so jj gets a bound
# Each commit's diff is against its auto-merged parents, so the partner side of a merge never shows in its files.
_FILES = 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'


def _is_commit(value: object) -> bool:
    return isinstance(value, str) and _COMMIT.fullmatch(value) is not None


def _references(data: dict, bookmark: str, boundary: str | None) -> list[str] | None:
    """The commits the request's own commits sit on, or None when a field they come from is missing or malformed."""
    parents = data["merge_parents"] if "merge_parents" in data else []
    if "merge_parents" in data and not (isinstance(parents, list) and parents and all(map(_is_commit, parents))):
        return None
    if "joined" not in data:
        return [bookmark, *parents]
    if boundary is not None:
        return [boundary, *parents[1:]]
    return [data["base"], *parents[1:]] if _is_commit(data.get("base")) else None


def own_changes(root: Path) -> list[str] | None:
    """The repo-relative paths request folder root changed itself, or None when its record is bad or jj log exits
    non-zero. A jj that cannot start or runs past the timeout raises, and the caller refuses."""
    record = TEAM_ROOT / "land" / "wo" / f"{root.name}.json"
    bookmark, boundary, problem = read_request_record(record, root)
    if problem:
        return None
    references = _references(json.loads(record.read_text()), bookmark, boundary)
    if references is None:
        return None
    # Not `jj diff -r '(R)..@'`: it diffs the whole range, so a partner's commits merged in after a join count as own.
    # jj log snapshots the working copy first, so an own edit not yet committed counts. jj prints paths relative
    # to its cwd, not to -R, so it runs in the folder to print repo-relative ones.
    log = subprocess.run(["jj", "log", "-R", str(root), "--no-graph", "-r", f"::@ ~ ::({'|'.join(references)})",
                          "-T", _FILES],
                         capture_output=True, text=True, cwd=root, stdin=subprocess.DEVNULL, timeout=_JJ_SECONDS)
    if log.returncode != 0:
        return None
    return sorted({line for line in log.stdout.splitlines() if line})
