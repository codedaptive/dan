# git_last_activity: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def git_last_activity(tree: Path, *, exact: bool = False) -> tuple[float | None, str | None]:
    """(epoch seconds of the tree's newest commit or edit, None) as git reads it, or (None, git's error) when git
    cannot read the tree. Edits are read from git's first 5000 changed paths, so a busier tree can look older than it
    is; with exact, such a tree gives (None, "more than 5000 changed paths") instead. Writes nothing."""
    head = git(tree, "log", "-1", "--format=%ct", check=False)
    if head.returncode:
        return None, (head.stderr or head.stdout).strip()[:160]
    last = float(head.stdout.strip() or 0)
    # Newest edit: the files git sees as changed (ignored build output excluded), never a walk of the tree
    # (problem 27, 2026-11-08: moot's migrated request trees took 3 h 20 min to walk and held every landing).
    newest = 0.0
    lines = git(tree, "status", "--porcelain", "--untracked-files=all", check=False).stdout.splitlines()
    if exact and len(lines) > 5000:
        return None, "more than 5000 changed paths"
    for line in lines[:5000]:
        try:
            newest = max(newest, (tree / line[3:].split(" -> ")[-1].strip('"')).stat().st_mtime)
        except OSError:
            newest = time.time()
    return max(last, newest), None
