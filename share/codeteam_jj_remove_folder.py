"""remove_folder: remove a named workspace and its folder, forgetting one whose folder is gone, or under history
"ccwuji" remove a ccwuji request folder, for codeteam_jj.remove_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def remove_folder(cwd, name, *, config, run=None) -> None:
    """Remove the named jj workspace, deleting its folder and git worktree; jj needs the name (trial 1, S4). Under history
    "ccwuji" a ccwuji request folder of that name is removed instead (below).

    When jj still tracks the workspace but its folder is gone, `jj workspace remove` fails with "Cannot access
    workspace"; then the workspace is forgotten in jj and its git worktree entry removed. A remove error of another
    kind, a root lookup that fails or prints nothing, or a folder that still exists raises the remove's error; a
    failing forget raises its own error and a failing git step a JjError saying jj forgot the workspace. An unknown
    name is jj's no-op.

    In a sparse folder `git status` lists every file outside the sparse paths as deleted (` D`), so those lines are
    not unsaved work (jj-land-publish-hand1.log:59-61).

    Under history "ccwuji" the git worktree in cwd's repository on branch req/<zone>/<name> is a ccwuji request folder
    and is removed with `ccwuji folder remove`; with no such worktree nothing is removed and no jj starts (as jj's no-op
    on an unknown name), and with more than one (two zones each holding a request of that name) JjError names their
    paths and nothing is removed.
    """
    if not name:
        raise ValueError("a folder name is required")
    if host.history() == "ccwuji":
        path = _ccwuji_request_folder(cwd, name, config, run)
        if path is not None:
            host.codeteam_ccwuji(["folder", "remove", path], cwd, config=config, run=run)
        return
    host.require_version(cwd, config=config, run=run)
    try:
        host._jj(["workspace", "remove", name], cwd, config, run)
        return
    except host.JjError as error:
        # jj 0.47.1 exits 1 with this text when the workspace's folder is gone, and only `workspace forget` clears
        # it. The text only triggers the check: the folder's own path decides (`workspace root --name` still
        # prints it, exit 0, when the folder is gone).
        if "Cannot access workspace" not in str(error):
            raise
        remove_error = error
    try:
        root = host._jj(["workspace", "root", "--name", name], cwd, config, run).stdout.strip()
    except host.JjError:
        raise remove_error
    if not root or (host.Path(cwd) / root).is_dir():
        raise remove_error
    host._jj(["workspace", "forget", name], cwd, config, run)
    # forget leaves git's worktree entry behind. `git worktree remove <path>` drops only this one; `prune` would
    # drop every missing entry in the repository, a tree on an unmounted disk included (D371). Without --force,
    # git refuses a folder that reappeared with changes instead of deleting it.
    try:
        host._git(["worktree", "remove", root], cwd, config, run)
    except host.JjError as error:
        raise host.JjError(f"jj forgot workspace {name}, but git worktree remove failed: {error}") from error


def _ccwuji_request_folder(cwd, name, config, run):
    """The path of the one worktree on branch refs/heads/req/<zone>/<name> for any zone, or None; JjError naming
    the paths when more than one zone has a request folder of that name."""
    path, found = None, []
    for line in host._git(["worktree", "list", "--porcelain"], cwd, config, run).stdout.splitlines():
        if line.startswith("worktree "):
            path = line.removeprefix("worktree ")
        elif line.startswith("branch refs/heads/req/") and line.endswith(f"/{name}"):
            found.append(path)
    if len(found) > 1:
        raise host.JjError(f"request folder {name} is held by more than one zone: {', '.join(found)}")
    return found[0] if found else None
