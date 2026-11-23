"""fix_folder: Kong's fix folder on a change's current commit, made as a request folder is, for codeteam_jj.fix_folder."""

from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_folder(repo, parent, revision, paths, *, config, run=None, lock=None) -> tuple[str, str, Path, str]:
    """Add the folder fix-<change[:12]> under parent, holding only paths, on the current commit of the change revision
    names (current_commit), and return (change, commit, folder, name). current_commit's refusals pass through; a
    folder that exists raises JjError; neither adds anything. A failure after `workspace add` (the sparse set, or the
    read of the folder's @-) leaves the folder and its workspace in place. Under history "mr" current_commit answers
    through git, then the add raises JjError at _jj_dir ("no jj repository") before any jj starts."""
    change, _ = host.current_commit(repo, revision, config=config, run=run)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if folder.exists():
        raise host.JjError(f"fix folder {folder} exists")
    # Added by change_id(), never by a commit ID: a commit ID given to workspace add makes a hidden pre-move copy
    # visible again; the change_id() revset names only the visible one.
    host._add_folder(repo, repo, folder, name, f"change_id({change})", paths, config, run, lock)
    return change, host._log(folder, "@-", host._LIST_COMMITS, config, run).strip(), folder, name
