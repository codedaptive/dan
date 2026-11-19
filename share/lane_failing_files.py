"""lane_failing_files: the test files a vitest log names as failing."""
from codeteam_vitest_failures import vitest_failures
from lane_strip_colour import lane_strip_colour


def lane_failing_files(text: str) -> list[str]:
    """Each file vitest_failures finds in text, once, in order of first appearance. text is colour stripped first with
    lane_strip_colour, whose full ECMA-48 parameter range vitest_failures' own strip lacks (`\\x1b[>4;2m`, `\\x1b[38:5:1m`)."""
    return list(dict.fromkeys(file for file, _ in vitest_failures(lane_strip_colour(text))))
