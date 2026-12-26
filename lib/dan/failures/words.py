"""File words from test-one and pytest failure summaries."""
from dan.model.strip_colour import lane_strip_colour


def failure_words(line: str, *, pytest_only: bool = False) -> list[str] | None:
    """The words one line names as failing, or None when it is not a failure line. test-one's
    `FAIL <files> (exit N, ..)` names each word before "(exit", a folder leg's label too; pytest's
    `FAILED <file>::<test>` and `ERROR <file>` name their first word's part before "::"."""
    line = lane_strip_colour(line)
    if not pytest_only and line.startswith("FAIL "):
        return line[len("FAIL "):].split("(exit")[0].split()
    if line.startswith(("FAILED ", "ERROR ")):
        return [w.split("::")[0] for w in line.split()[1:2]]
    return None
