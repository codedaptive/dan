"""Whether the orc's git command writes only the index, not the worktree (D587)."""


def orc_index_only(sub: str, rest: list[str]) -> bool:
    """True for git restore --staged/-S without --worktree/-W, which writes only the index.

    Only the words before the first bare `--` are judged: the words after it are pathspecs,
    so a file named `--staged` never counts as the option.
    """
    opts = set(rest[:rest.index("--")] if "--" in rest else rest)
    return sub == "restore" and bool({"--staged", "-S"} & opts) and not {"--worktree", "-W"} & opts
