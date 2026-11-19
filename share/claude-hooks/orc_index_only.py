"""Whether the orc's git command writes only the index, not the worktree (D587)."""


def orc_index_only(sub: str, rest: list[str]) -> bool:
    """True for git restore --staged/-S without --worktree/-W, which writes only the index."""
    return sub == "restore" and bool({"--staged", "-S"} & set(rest)) and not {"--worktree", "-W"} & set(rest)
