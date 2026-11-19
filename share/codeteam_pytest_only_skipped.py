"""pytest_only_skipped: whether one output line is a pytest summary of a run where every test was skipped.

pytest exits 0 when it skips every test it collected, so its exit code alone reads such a run as a pass; the summary
line is what says no test ran. Deselected tests and warnings are not a run either.
"""
import re

# pytest's stats line, `=` padding allowed: "89 skipped in 1.20s",
# "===== 3 skipped, 2 deselected, 1 warning in 0.10s =====".
_SUMMARY = re.compile(r"^=*\s*(\d+ \w+(?:, \d+ \w+)*) in [\d.]+s\b")
_RAN = {"passed", "failed", "error", "errors", "xfailed", "xpassed"}


def pytest_only_skipped(line: str) -> bool:
    """True when the stripped line is a pytest stats line that counts skipped tests and none that ran."""
    match = _SUMMARY.match(line.strip())
    if not match:
        return False
    words = {item.split()[1] for item in match.group(1).split(", ")}
    return "skipped" in words and not words & _RAN
