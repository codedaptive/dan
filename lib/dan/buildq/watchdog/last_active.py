from pathlib import Path

from dan.buildq.warm_held import warm_held
from dan.model.errors import GitError


def last_active(ports, tree, dirs):
    """The newest of: the last commit, the index (git add, checkout), the files git sees as changed (as D246's idle
    check), and each build folder and its top entries (a build writes there). Never a walk of the tree. A held warm
    lock (the worktree hook's detached warm build) counts as now."""
    times = []
    repo = str(tree)
    try:
        changed = ports.git.status(repo, untracked="all")
    except GitError:
        changed = {}
    for path in list(changed)[:5000]:
        try:
            times.append(ports.files.info(tree / path).mtime)
        except OSError:
            pass
    try:
        times.extend(commit.timestamp for commit in ports.git.log(repo, limit=1))
    except GitError:
        pass  # An unborn HEAD has no last commit.
    try:
        gd = ports.git.git_dir(repo)
    except GitError:
        gd = None
    for p in [Path(gd) / "index"] if gd else []:
        try:
            times.append(ports.files.info(p).mtime)
        except OSError:
            pass
    if gd and warm_held(ports.files, Path(gd) / "codeteam-warm.lock"):
        times.append(ports.clock.now())
    for d in dirs:
        for p in [d, *ports.files.glob(d, "*")[:200]]:
            try:
                times.append(ports.files.info(p, follow=False).mtime)
            except OSError:
                pass
    return max(times or [0])
