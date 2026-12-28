from dan.hooks.zone_guard.program_text import program_text


def program_text_index(cmd: str, words: list[str]) -> int | None:
    """Index of the word holding inline Python, Perl or Node code, including a switch glued to its code."""
    program = program_text(cmd, words)
    return program[0] if program else None
