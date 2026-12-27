"""The worktrees that keep a fake publication from moving the base branch."""


def base_checkouts(git, repo, base):
    """The path of every worktree on refs/heads/<base> that is not prunable, in worktree order."""
    ref = "refs/heads/" + base
    return tuple(w.path for w in git.worktrees(repo) if w.branch == ref and not w.prunable)
