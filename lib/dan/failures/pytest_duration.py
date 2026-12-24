import re

_DURATION = re.compile(r"^\s*(\d+(?:\.\d+)?)s\s+(setup|call|teardown)\s+(\S.*?)\s*$")


def pytest_duration(line: str) -> tuple[float, str, str] | None:
    match = _DURATION.fullmatch(line)
    if match is None:
        return None
    return float(match[1]), match[2], match[3]
