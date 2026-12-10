from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def clean_integration_folder(team: Team, folder: Path) -> None:
    """The integration folder clean before a landing moves integration (SPEC v5.5 §8 step 1): its git status, untracked
    files included and ignored ones not, is read. A changed or untracked build lockfile (a basename in
    lane_walls.LOCKFILES) is the output of a build run there: a tracked one goes back to the folder's HEAD, in the index
    and the work tree, and an untracked one is removed. Any other changed or untracked path is someone's work: refused,
    exit 5, naming every such path, with nothing restored, removed or moved."""
    # share/lane_walls.py is the zone guard's one list of lockfiles; share/ is on sys.path in codeteam-land.
    import lane_walls
    tracked, untracked, other = [], [], []
    for status, path in _status(folder):
        if host.Path(path).name not in lane_walls.LOCKFILES:
            other.append(path)
        elif status == "??":
            untracked.append(path)
        else:
            tracked.append(path)
    if other:
        host.die(f"land-change: the integration folder {folder} holds changes that are not build output: "
                 f"{', '.join(other)}; nothing moved")
    if tracked:
        host.git(folder, "restore", "--source=HEAD", "--staged", "--worktree", "--", *tracked)
    for path in untracked:
        (folder / path).unlink()


def _status(folder: Path) -> list[tuple[str, str]]:
    """(XY status, path) for each changed or untracked path in folder, from `git status --porcelain -z`. A rename or
    copy names its source after its path; the source is listed too, as changed."""
    fields = host.git(folder, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0")
    rows, i = [], 0
    while i < len(fields) and fields[i]:
        status, path = fields[i][:2], fields[i][3:]
        rows.append((status, path))
        if status[0] in "RC":
            i += 1
            rows.append((status, fields[i]))
        i += 1
    return rows
