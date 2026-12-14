"""The files named by vitest failures."""
from .vitest_failures import vitest_failures


def lane_failing_files(text: str) -> list[str]:
    """One entry per file, in order of first appearance."""
    return list(dict.fromkeys(file for file, _ in vitest_failures(text)))
