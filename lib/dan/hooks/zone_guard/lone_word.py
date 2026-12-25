def lone_word(commands: list[tuple[list[str], dict, list[str]]]) -> bool:
    """Whether `commands` (argument_commands' tuples) are one command of a single word as written."""
    return len(commands) == 1 and len(" ".join(commands[0][0]).split()) == 1
