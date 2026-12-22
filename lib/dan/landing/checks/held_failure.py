import re

from dan.landing.checks.names_test import names_test
from dan.landing.landing.placement import PLACE


def held_failure(lines: list[str], failure: str) -> bool:
    place = re.match(PLACE, failure)
    for line in lines:
        if line == failure:
            return True
        recorded = re.match(PLACE, line)
        if place and recorded and recorded.groups() == place.groups():
            return True
        if names_test(line.partition(": ")[0], failure):
            return True
    return False
