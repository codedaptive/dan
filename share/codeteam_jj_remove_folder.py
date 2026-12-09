"""remove_folder: remove a ccwuji request folder by name, for codeteam_jj.remove_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def remove_folder(cwd, name, *, config=None, run=None) -> None:
    """Remove the ccwuji request folder of that name: the git worktree in cwd's repository on branch
    req/<zone>/<name>, removed with `ccwuji folder remove`. With no such worktree nothing is removed (an unknown name
    is a no-op), and with more than one (two zones each holding a request of that name) JjError names their paths and
    nothing is removed.
    """
    if not name:
        raise ValueError("a folder name is required")
    path = _ccwuji_request_folder(cwd, name, config, run)
    if path is not None:
        host.codeteam_ccwuji(["folder", "remove", path], cwd, config=config, run=run)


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
