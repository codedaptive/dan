"""drop_jj_folder: remove a zone or integration folder left from a team's jj history, with no unsaved edit, for
codeteam_jj.drop_jj_folder."""

import shutil

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def drop_jj_folder(repo, folder, *, config=None, run=None) -> None:
    """Forget the leftover jj workspace in folder and delete the folder (SPEC v5.5, moving every team, step 4: each jj
    zone and integration folder is removed; the repository's .jj stays).

    Refuses with JjError naming the folder, and removes nothing, when folder is repo itself, when folder has no `.jj`
    directory at its top (a ccwuji folder has none, and jj run there would climb to an ancestor repository and could
    read an empty diff), or when `jj diff -r @` lists any path (an unsaved edit). `jj workspace forget`, run in the
    folder, forgets that workspace and removes its git worktree entry; then the folder is deleted.

    jj runs through _jj; config is optional and not read."""
    folder = host.Path(folder)
    if folder.resolve() == host.Path(repo).resolve():
        raise host.JjError(f"drop_jj_folder: {folder} is the repository itself")
    if not (folder / ".jj").is_dir():
        raise host.JjError(f"drop_jj_folder: {folder} has no leftover .jj folder at its top")
    if host._jj(["diff", "-r", "@", "--name-only"], folder, config, run).stdout.strip():
        raise host.JjError(f"drop_jj_folder: {folder} has unsaved edits")
    host._jj(["workspace", "forget"], folder, config, run)
    shutil.rmtree(folder)
