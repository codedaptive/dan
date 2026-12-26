from __future__ import annotations

import re

from dan.landing.landing.outcomes import ZONE_TEST_SUMMARY

_NO_TESTS_LINE = re.compile(r"^test-one: .+: no tests$", re.M)


def selected_no_tests(text: str) -> bool:
    verdicts = {verdict for verdict, _ in ZONE_TEST_SUMMARY.findall(text)}
    return verdicts == {"NO TESTS"} or (not verdicts and _NO_TESTS_LINE.search(text) is not None)
