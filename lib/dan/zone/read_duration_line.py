import re

_DURATION_LINE = re.compile(r"^\s*(\d+(?:\.\d+)?)s\s+(setup|call|teardown)\s+(\S.*?)::")


def read_duration_line(line: str) -> tuple[float, str, str] | None:
    m = _DURATION_LINE.match(line)
    return None if m is None else (float(m.group(1)), m.group(3), line[m.end(3):])
