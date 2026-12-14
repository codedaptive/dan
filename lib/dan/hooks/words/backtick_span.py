# A backslash in a backtick span is removed before these; inside double quotes before `"` too.
_BACKTICK_ESCAPES = {False: "$`\\", True: "$`\\\""}


def backtick_span(scan, dq: bool) -> list[str]:
    """The text of the backtick span at scan.i of the SubstitutionScan `scan`, its escapes removed (in double quotes
    when `dq`), and scan.i past its closing backtick. Raises ValueError when it never closes."""
    cmd, out, j = scan.cmd, [], scan.i + 1
    while j < len(cmd) and cmd[j] != "`":
        if cmd[j] == "\\" and j + 1 < len(cmd):
            out.append(cmd[j + 1] if cmd[j + 1] in _BACKTICK_ESCAPES[dq] else cmd[j:j + 2])
            j += 2
        else:
            out.append(cmd[j])
            j += 1
    if j >= len(cmd):
        raise ValueError("a backtick span never closes")
    scan.i = j + 1
    return ["".join(out)]
