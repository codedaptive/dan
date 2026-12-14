def arithmetic_span(scan, start: int, dq: bool) -> list[str] | None:
    """The spans inside the arithmetic whose `((` ends just before index `start` of the SubstitutionScan `scan`
    (`$((`, or `((` in code), up to the `))` that closes it, its parens counted from 2; scan.i is left past it. In
    double quotes when `dq`. Its `<<` is a shift and its `#` no comment. None, with scan.i and the pending here-docs
    as they were, when a `)` brings it from depth 2 to 1 without another `)` right after: bash and zsh then read it
    as `$(` or `(` and a subshell. Raises ValueError when it never closes."""
    at, pending = scan.i, len(scan.heredocs)
    scan.i, found, depth = start, [], 2
    while depth:
        if scan.i >= len(scan.cmd):
            raise ValueError("an arithmetic span never closes")
        scan.glue()
        got = scan.expansion(dq)
        if got is not None:
            found += got
            continue
        c = scan.cmd[scan.i]
        if c == ")" and depth == 2 and not scan.cmd.startswith(")", scan.i + 1):
            scan.i = at
            del scan.heredocs[pending:]
            return None
        depth += (c == "(") - (c == ")")
        scan.i += 1
    return found
