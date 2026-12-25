"""The verb of a `ccwuji` command, the word check_ccwuji judges it by (SPEC-branch-flow-v5.5 §8, "What an agent
runs")."""
from dan.hooks.zone_guard.ccwuji_words import ccwuji_words


def ccwuji_verb(args: list[str]) -> str:
    """The first word of `args` after ccwuji's known global options; "" when there is none. An unknown option there is
    returned itself, so it matches no allowed verb and the command is refused."""
    return next(iter(ccwuji_words(args)), "")
