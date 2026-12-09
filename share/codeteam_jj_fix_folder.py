"""fix_folder: Kong's fix folder for a change, made as a request folder is, for codeteam_jj.fix_folder."""

from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_folder(repo, parent, revision, paths, *, config=None, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Add the folder fix-<change[:12]> under parent, holding only paths, for the change revision names
    (current_commit), and return (change, commit, folder, name), commit being the folder's starting commit.
    current_commit's refusals pass through; a folder that exists raises JjError; neither adds anything.

    The folder is a ccwuji request folder of the zone whose squash carries the change (_squash_by_change, which
    refuses unless exactly one does; add_request_folder), so it sits on the zone's tip: the change's squash while the
    zone has not moved past it. commit is the folder's HEAD, and lock is not used. Removing it is remove_folder's
    (`ccwuji folder remove` of branch req/<zone>/<name>), and folding the fix back is the rework that unchanged_since
    sees: neither needs code here."""
    change, _ = host.current_commit(repo, revision, config=config, run=run)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    zone, _, _ = host._squash_by_change(repo, change, config, run)
    host.add_request_folder(repo, None, folder, name, f"zone/{zone}", paths, config=config, run=run)
    return change, host._git(["rev-parse", "HEAD"], folder, config, run).stdout.strip(), folder, name
