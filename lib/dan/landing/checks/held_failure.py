import re

from dan.landing.checks.failure_mentions import failure_mentions
from dan.landing.landing.placement import PLACE


def held_failure(lines: list[str], failure: str) -> bool:
    place = re.match(PLACE, failure)
    for line in lines:
        if line == failure:
            return True
        recorded = re.match(PLACE, line)
        if place and recorded and recorded.groups() == place.groups():
            return True
        if failure_mentions(line.partition(": ")[0], failure):
            return True
    return False
