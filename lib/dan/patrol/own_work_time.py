"""When a work order's tree last moved, judged by its own commits."""
from dan.model.errors import GitError


def own_work_time(git, tree, base) -> float | None:
    """The time of the last commit in tree when it has a commit of its own past base; None when it has none, base is
    empty, or git cannot answer."""
    if not base:
        return None
    try:
        if not git.count_since(str(tree), base):
            return None
    except (GitError, ValueError):
        return None
    return commit_time(git, tree, empty=0.0)


def commit_time(git, tree, *, empty=None):
    """An unknown log cannot prove that a review target has been quiet."""
    try:
        at = git.tip_time(str(tree))
        return at if at is not None else empty
    except (GitError, ValueError):
        return None
