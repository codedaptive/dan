import re

from dan.landing.landing.placement import PLACE


def held_failure(lines: list[str], failure: str) -> bool:
    place = re.match(PLACE, failure)
    for line in lines:
        if line == failure:
            return True
        recorded = re.match(PLACE, line)
        if place and recorded and recorded.groups() == place.groups():
            return True
        test = line.partition(": ")[0]
        if _named(test, failure):
            return True
        if test.partition("::")[0] == failure.partition(":")[0] and _named(test.rsplit("::", 1)[-1], failure):
            return True
    return False


def _named(test: str, failure: str) -> bool:
    return re.search(rf"(?<![\w:]){re.escape(test)}(?![\w])", failure) is not None
