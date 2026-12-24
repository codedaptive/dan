from collections.abc import Callable


def report_layout_failure(write: Callable[[str], None], action: str, lines: list[str]) -> None:
    for line in lines:
        write(line)
    write(f"{action}: REFUSED: the layout check failed")
