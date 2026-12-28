import re


def heredoc_bodies(
    cmd: str, newline: int, pending: list[tuple[str, bool, bool]]
) -> tuple[list[tuple[int, int, bool]], int]:
    """Where the bodies of the here-docs `pending` stand in `cmd`: each (delimiter, literal, dash), in the order their
    `<<` stand on one line, their bodies following the newline at index `newline` one after another. Gives
    (start, end, literal) for each body and the index just past the last delimiter line. A body ends at the first
    line after the body before it that is exactly its delimiter, or, for `<<-` (dash), tabs and then the delimiter,
    the rule ShellReader.HEREDOC follows. Raises ValueError when a body has no such line."""
    bodies, at = [], newline
    for delimiter, literal, dash in pending:
        tabs = r"\t*" if dash else ""
        end = re.compile(rf"\n{tabs}{re.escape(delimiter)}(?=\n|\Z)").search(cmd, at)
        if end is None:
            raise ValueError(f"the here-doc {delimiter} never ends")
        bodies.append((at + 1, end.start(), literal))
        at = end.end()
    return bodies, at
