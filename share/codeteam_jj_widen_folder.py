"""widen_folder: add the paths a folder's checkout lacks, never removing one, for codeteam_jj.widen_folder."""

import json
from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_GITDIR = "gitdir: "


def widen_folder(folder, paths, *, config=None, run=None, wait=True) -> tuple[str, ...]:
    """Widen a ccwuji folder, never removing a path; the folder's checked-out branch decides how.

    On zone/<z> it runs `ccwuji folder refresh`, which sets the zone paths of ccwuji's config and brings the folder to
    the zone's tip; paths are not used and the return is the sparse paths the folder holds after that it did not
    before, in sparse_list's order. On req/<z>/<name> each of uncovered_paths(folder, paths, sparse paths, the paths
    the request's record holds) is added with its own `ccwuji need`, in order, so the widen lasts, and those are
    returned: a path the record already holds and the cone already checks out needs nothing. On zone/ a folder whose
    sparse set held ".", the whole tree, returns (), and on req/ such a folder runs no `ccwuji need` and returns ().
    On any other branch, or none, JjError names the folder and nothing runs after the branch read. wait goes to each
    ccwuji call (`folder refresh`, each `need`): with wait True a refusal on a held Wuji lock is waited out
    (codeteam_ccwuji); with wait False it raises after one call. A widen for one run uses widen_for_run, which records
    no need."""
    branch = host._git(["branch", "--show-current"], folder, config, run).stdout.strip()
    if branch.startswith("zone/"):
        before = set(host.sparse_list(folder, config=config, run=run))
        host.codeteam_ccwuji(["folder", "refresh", str(folder)], folder, config=config, run=run, wait=wait)
        return tuple(path for path in host.sparse_list(folder, config=config, run=run)
                     if "." not in before and path not in before)
    if not branch.startswith("req/"):
        raise host.JjError(f"widen_folder: {folder} is on {branch or 'no branch'}, neither a zone nor a request "
                           "folder")
    have = set(host.sparse_list(folder, config=config, run=run))
    missing = tuple(host.uncovered_paths(folder, paths, have, _recorded_paths(folder)))
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_ccwuji(["need", path], folder, config=config, actor=None, run=run, wait=wait)
    return missing


def _recorded_paths(folder) -> list[str]:
    """The "work_order_paths" then the "needed_paths" of the wuji-folder.json in the git dir that folder/.git names
    (a file "gitdir: <path>", a relative path resolved against folder). Files only, with no git call: [] when any of
    it is missing or unreadable."""
    try:
        line = (Path(folder) / ".git").read_text().partition("\n")[0].rstrip("\r")
        if not line.startswith(_GITDIR):
            return []
        record = json.loads((Path(folder) / line[len(_GITDIR):] / "wuji-folder.json").read_text())
    except (OSError, ValueError):   # a .git folder reads as OSError; ValueError: bad JSON or not UTF-8
        return []
    if not isinstance(record, dict):
        return []
    return [*(record.get("work_order_paths") or []), *(record.get("needed_paths") or [])]
