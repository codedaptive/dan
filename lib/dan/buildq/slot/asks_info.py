from collections.abc import Set

from dan.buildq.slot.before_separator import before_separator
from dan.buildq.slot.ccjin_info import CCJIN_INFO


def asks_info(sub: str, args: list[str], flags: Set[str] = CCJIN_INFO) -> bool:
    """True when one of flags stands after the ccjin verb sub and before any `--`; for run, only as the first word
    after the verb."""
    words = before_separator(args)
    if sub not in words:
        return False
    after = words[words.index(sub) + 1:]
    return not flags.isdisjoint(after[:1] if sub == "run" else after)
