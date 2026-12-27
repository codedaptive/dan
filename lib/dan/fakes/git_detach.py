"""Detach an in-memory checkout as git switch --detach does, keeping uncommitted changes."""
from dan.model.errors import GitError


def detach(git, repo, revision):
    w = git.working(repo)
    key = git.resolve(repo, revision + "^{commit}")
    new = git._contents(repo, key)
    born = w.detached or w.branch in git._repo(repo).refs
    moved = git.changed_paths(repo, "HEAD", key) if born else sorted(new)
    if w.conflicts or w.merging or git.status(repo).keys() & set(moved):
        raise GitError("local changes")
    for target in (w.index, w.files):
        for path in moved:
            if path in new:
                target[path] = new[path]
            else:
                target.pop(path, None)
    w.branch = None
    git._move_head(repo, key)
