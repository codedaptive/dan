from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def rewritten_program(program: str, rest: list[str]) -> bool:
    """Whether `program` is a word the shell rewrites (shell_rewrites) with a word after it in `rest` that is not an
    option, so it may run a git subcommand."""
    return shell_rewrites(program) and any(not word.startswith("-") for word in rest)
