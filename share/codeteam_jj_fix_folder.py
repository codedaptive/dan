"""fix_folder: Kong's fix folder for a change, made as a request folder is, for codeteam_jj.fix_folder."""

from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_folder(repo, parent, revision, paths, *, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Create fix-<change[:12]> under parent and return (change, commit, folder, name).

    The unique squash at refs/wuji/squash/* or refs/wuji/request-squash/*/* identifies
    the zone. The folder starts at that zone's tip, and commit is the folder's HEAD.
    An existing folder raises JjError. lock is unused."""
    change, _ = host.current_commit(repo, revision, run=run)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    zone, _, _ = host._squash_by_change(repo, change, run=run)
    host.add_request_folder(repo, None, folder, name, f"zone/{zone}", paths, run=run)
    return change, host._git(["rev-parse", "HEAD"], folder, run=run).stdout.strip(), folder, name
