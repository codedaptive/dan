import os
import subprocess
import time
from pathlib import Path


def warm_held(lock):
    """True while someone holds the flock on a warm lock file."""
    import fcntl
    try:
        fd = os.open(str(lock), os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


def last_active(tree, dirs):
    """The newest of: the last commit, the index (git add, checkout), the files git sees as changed (as D246's idle
    check), and each build folder and its top entries (a build writes there). Never a walk of the tree. A held warm
    lock (the worktree hook's detached warm build) counts as now."""
    times = []
    st = subprocess.run(["git", "-C", str(tree), "status", "--porcelain", "--untracked-files=all"], capture_output=True,
                        text=True)
    for line in st.stdout.splitlines()[:5000]:
        try:
            times.append((tree / line[3:].split(" -> ")[-1].strip('"')).stat().st_mtime)
        except OSError:
            pass
    r = subprocess.run(["git", "-C", str(tree), "log", "-1", "--format=%ct"], capture_output=True, text=True)
    if r.stdout.strip():
        times.append(float(r.stdout.strip()))
    gd = subprocess.run(["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-dir"],
                        capture_output=True, text=True).stdout.strip()
    for p in [Path(gd) / "index"] if gd else []:
        try:
            times.append(p.stat().st_mtime)
        except OSError:
            pass
    if gd and warm_held(Path(gd) / "codeteam-warm.lock"):
        times.append(time.time())
    for d in dirs:
        for p in [d, *list(d.iterdir())[:200]]:
            try:
                times.append(p.lstat().st_mtime)
            except OSError:
                pass
    return max(times or [0])
