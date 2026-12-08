"""fix_folder: Kong's fix folder for a change, made as a request folder is, for codeteam_jj.fix_folder."""

from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_folder(repo, parent, revision, paths, *, config, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Add the folder fix-<change[:12]> under parent, holding only paths, for the change revision names
    (current_commit), and return (change, commit, folder, name), commit being the folder's starting commit.
    current_commit's refusals pass through; a folder that exists raises JjError; neither adds anything.

    Under history "jj" the folder sits on the change's current commit. A failure after `workspace add` (the sparse
    set, or the read of the folder's @-) leaves the folder and its workspace in place.

    Under history "ccwuji" the folder is a ccwuji request folder of the zone whose squash carries the change
    (_squash_by_change, which refuses unless exactly one does), so it sits on the zone's tip: the change's squash
    while the zone has not moved past it. commit is the folder's HEAD, and lock is not used. Removing it is
    remove_folder's (`ccwuji folder remove` of branch req/<zone>/<name>), and folding the fix back is the rework that
    unchanged_since sees: neither needs code here."""
    change, _ = host.current_commit(repo, revision, config=config, run=run)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    if host.history() == "ccwuji":
        return change, _ccwuji_fix_folder(repo, folder, name, change, paths, config, run), folder, name
    # Added by change_id(), never by a commit ID: a commit ID given to workspace add makes a hidden pre-move copy
    # visible again; the change_id() revset names only the visible one.
    host._add_folder(repo, repo, folder, name, f"change_id({change})", paths, config, run, lock)
    return change, host._log(folder, "@-", host._LIST_COMMITS, config, run).strip(), folder, name


def _ccwuji_fix_folder(repo, folder, name, change, paths, config, run) -> str:
    # `ccwuji folder request` on the squash's zone (add_request_folder); returns the folder's HEAD.
    zone, _, _ = host._squash_by_change(repo, change, config, run)
    host.add_request_folder(repo, None, folder, name, f"zone/{zone}", paths, config=config, run=run)
    return host._git(["rev-parse", "HEAD"], folder, config, run).stdout.strip()
