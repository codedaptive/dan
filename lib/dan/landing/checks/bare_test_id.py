import re


def bare_test_id(text: str) -> str:
    return re.sub(r"^[A-Za-z][\w-]*:(?=[^\s:\d])", "", text, count=1)
