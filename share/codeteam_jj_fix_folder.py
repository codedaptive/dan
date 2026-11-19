"""fix_folder: Kong's fix workspace on a change's current commit, for codeteam_jj.fix_folder."""

from pathlib import Path
import re

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# jj writes change IDs in the letters k-z and commit IDs in hex, so the two never overlap.
_CHANGE_ID = re.compile(r"[k-z]+")
_COMMIT_ID = re.compile(r"[0-9a-f]+")


def fix_folder(repo, parent, revision, *, config, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Add a full workspace fix-<change[:12]> under parent on the current commit of the change revision names (a
    change ID, or a commit ID of it, hidden or not), and return (change, commit, folder, name). Refuses with
    ValueError a revision that is neither ID, before any jj call; with JjError a change with no visible commit or a
    folder that exists; with Divergent a change with more than one visible commit."""
    is_change = _CHANGE_ID.fullmatch(revision)
    if not is_change and not _COMMIT_ID.fullmatch(revision):
        raise ValueError(f"{revision!r} is neither a change ID nor a commit ID")
    host._jj_dir(repo)
    host.require_version(repo, config=config, run=run)
    # jj log reads a hidden commit by its ID too, so an old commit of a moved change still names its change.
    named = revision if is_change else host._log(repo, revision, 'change_id ++ "\\n"', config, run).strip()
    # Change and commit together: a prefix of the change ID comes back as the full one.
    rows = [line.split() for line in
            host._log(repo, f"change_id({named})", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run).splitlines()
            if line.strip()]
    if not rows:
        raise host.JjError(f"change {named} has no visible commit")
    change = rows[0][0]
    if len(rows) > 1:
        raise host.Divergent(change, [commit for _, commit in rows], retry="fix-folder")
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    with (lock or host._exclusive)(Path(repo) / ".jj" / host.LOCK_NAME):
        # Added by change_id(), never by a commit ID: a commit ID given to workspace add makes a hidden pre-move copy
        # visible again, leaving the change divergent (mortar, ytqvnllt 2da71a55); the revset names only the visible one.
        host._jj(["workspace", "add", str(folder), "--name", name, "-r", f"change_id({change})"], repo, config, run)
    return change, host._log(folder, "@-", host._LIST_COMMITS, config, run).strip(), folder, name
