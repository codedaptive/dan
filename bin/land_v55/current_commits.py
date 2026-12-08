from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def current_commits(tree: Path, commits: list[str], cfg: Path, exact: bool = False) -> list[str]:
    """The current commit of each commit ID's change, in order (codeteam_jj.current_commit). A commit ID read earlier
    may name a commit a rewrite has hidden since; handing it to `jj new`, a rebase, `squash --into` or `bookmark move
    --to` revives it and its change goes divergent, so a land path passes the current commit instead. With exact, a
    commit that is no longer current raises JjError naming the change, the commit read
    and its current commit, for a caller that must act on exactly the commits it read. A change with no visible commit
    raises JjError, one with more than one Divergent. Under history "ccwuji" the list comes back as it is with no call:
    git commits are never hidden. Nothing is locked: a rewrite after this read can still hide a returned commit."""
    if host.codeteam_jj.history() == "ccwuji":
        return list(commits)
    current = []
    for commit in commits:
        change, now = host.codeteam_jj.current_commit(host.Path(tree), commit, config=cfg)
        if exact and now != commit:
            raise host.codeteam_jj.JjError(f"change {change} moved after it was read: commit {commit} is hidden, "
                                           f"its current commit is {now}; no merge was made and no bookmark moved")
        current.append(now)
    return current
