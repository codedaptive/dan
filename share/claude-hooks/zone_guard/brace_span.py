def brace_span(scan, dq: bool) -> list[str]:
    """The spans inside the `${ }` at scan.i of the SubstitutionScan `scan`, up to its matching `}` (a nested `${`
    is read by the same rule), and scan.i past it; in double quotes when `dq`. Inside it a `#` is never a comment and
    a `)` never closes an enclosing $( ) span; `$( )`, `$(( ))`, backtick and `${ }` spans are found and backslash
    escapes skipped. Raises ValueError when it never closes or holds a `'` or `"`, which change where bash and zsh
    find its end."""
    scan.i += 2
    found = []
    while True:
        if scan.i >= len(scan.cmd):
            raise ValueError("a ${ } span never closes")
        scan.glue()
        c = scan.cmd[scan.i]
        if c in "'\"":
            raise ValueError("a ${ } span holds a quote")
        if c == "}":
            scan.i += 1
            return found
        got = scan.expansion(dq)
        if got is None:
            scan.i += 1
        else:
            found += got
