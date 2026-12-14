from dan.hooks.harness_guard.stand_ins import STAND_INS

_PATTERN = {ord(STAND_INS[c]): c for c in "*?[]"}


def unquoted_value(value: str) -> str:
    """What a variable holding `value` gives an unquoted `$NAME`: the shell matches the *, ? and [ ] of a variable's
    value as a pattern however they were quoted when it was set, so their stand-ins are turned back; its braces, `~`,
    `$` and backticks stay literal, since the shell expands none of them in a variable's value."""
    return value.translate(_PATTERN)
