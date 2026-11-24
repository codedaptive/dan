# git_last_activity: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def git_last_activity(tree: Path) -> tuple[float | None, str | None]:
    """(epoch seconds of the tree's newest commit or edit, None) as git reads it, or (None, git's error) when git
    cannot read the tree. Writes nothing."""
    head = git(tree, "log", "-1", "--format=%ct", check=False)
    if head.returncode:
        return None, (head.stderr or head.stdout).strip()[:160]
    last = float(head.stdout.strip() or 0)
    # Newest edit: the files git sees as changed (ignored build output excluded), never a walk of the tree
    # (problem 27, 2026-11-08: moot's migrated request trees took 3 h 20 min to walk and held every landing).
    newest = 0.0
    st = git(tree, "status", "--porcelain", "--untracked-files=all", check=False)
    for line in st.stdout.splitlines()[:5000]:
        try:
            newest = max(newest, (tree / line[3:].split(" -> ")[-1].strip('"')).stat().st_mtime)
        except OSError:
            newest = time.time()
    return max(last, newest), None
