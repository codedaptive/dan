# rechecked_commit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def rechecked_commit(commits: list[str], pending: list[str], T: str | None,
                     is_ancestor: Callable[[str, str], bool], inner: set[str] = frozenset()) -> str | None:
    """The newest landing commit with no pending recheck at or before it; never one inside a --with set (D368)."""
    for C in commits:
        if T is not None and not is_ancestor(T, C):
            break
        if C not in inner and not any(is_ancestor(M, C) for M in pending):
            return C
        if C == T:
            break
    return None
