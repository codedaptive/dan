from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.segments import segments


def multiple_commands(cmd: str, body_count: int) -> bool:
    if body_count > 1:
        return True
    try:
        return len(segments(tokens(cmd))) > 1
    except ValueError:
        return True
