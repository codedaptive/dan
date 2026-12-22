import re

from dan.landing.checks.bare_test_id import bare_test_id


def failure_mentions(test: str, failure: str) -> bool:
    test = bare_test_id(test)
    if not test:
        return False
    failure = bare_test_id(failure)
    return _token(test, failure) or (
        test.partition("::")[0] == failure.partition(":")[0] and _token(test.rsplit("::", 1)[-1], failure)
    )


def _token(name: str, failure: str) -> bool:
    return re.search(rf"(?<![\w:]){re.escape(name)}(?![\w])", failure) is not None
