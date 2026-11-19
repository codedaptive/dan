"""lane_failing_files: the test files a vitest log names as failing."""
from codeteam_vitest_failures import vitest_failures


def lane_failing_files(text: str) -> list[str]:
    """Each file vitest_failures finds in text, once, in order of first appearance."""
    return list(dict.fromkeys(file for file, _ in vitest_failures(text)))
