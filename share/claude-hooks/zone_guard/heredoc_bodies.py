import re


def heredoc_bodies(cmd: str, newline: int, pending: list[re.Match]) -> tuple[list[tuple[int, int, bool]], int]:
    """Where the bodies of the here-docs `pending` stand in `cmd`: their tokens._HEREDOC matches, in the order their
    `<<` stand on one line, whose bodies follow the newline at index `newline` one after another. Gives
    (start, end, literal) for each body, literal when its delimiter is quoted or escaped, and the index just past
    the last delimiter line. Each body ends at the first line after the body before it that holds its delimiter
    alone (blanks around it allowed, as tokens._HEREDOC allows). Raises ValueError when a body has no such line."""
    bodies, at = [], newline
    for m in pending:
        delimiter = m.group(2)
        end = re.compile(rf"\n[ \t]*{re.escape(delimiter)}[ \t]*(?=\n|$)").search(cmd, at)
        if end is None:
            raise ValueError(f"the here-doc {delimiter} never ends")
        bodies.append((at + 1, end.start(), bool(m.group(1)) or "\\" in cmd[m.start():m.start(2)]))
        at = end.end()
    return bodies, at
