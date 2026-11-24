def brace_span(scan, dq: bool) -> list[str]:
    """The spans inside the `${ }` at scan.i of the SubstitutionScan `scan`, up to its matching `}` (a nested `${`
    is read by the same rule), and scan.i past it; in double quotes when `dq`. Inside it a `#` is never a comment and
    a `)` never closes an enclosing $( ) span; `$( )`, `$(( ))`, backtick and `${ }` spans are found and backslash
    escapes skipped. A `"..."` inside it is a double-quoted string whose spans are found and whose `}` does not close
    it. Outside double quotes a `'...'` (or `$'...'`) is a literal run: no spans, and its `}` does not close it.
    Inside double quotes a `'` is a plain character, but bash reads a `}` between it and the next `'` as quoted and
    zsh as the closer, so such a `}` raises ValueError; so does a `${ }` that never closes."""
    scan.i += 2
    found, partner = [], -1
    while True:
        if scan.i >= len(scan.cmd):
            raise ValueError("a ${ } span never closes")
        scan.glue()
        c = scan.cmd[scan.i]
        if c == "}":
            scan.i += 1
            return found
        if c == '"':
            found += scan.double(dq)
        elif not dq and (c == "'" or scan.cmd.startswith("$'", scan.i)):
            scan.quoted(dq)
        elif c == "'":
            partner = -1 if scan.i == partner else _single_in_double(scan)
            scan.i += 1
        else:
            got = scan.expansion(dq)
            found += [] if got is None else got
            scan.i += got is None


def _single_in_double(scan) -> int:
    """The index of the `'` pairing with the opening `'` at scan.i inside a double-quoted `${ }` (-1 for none).
    Raises ValueError when a `}` stands between them, which bash and zsh read differently."""
    j = scan.cmd.find("'", scan.i + 1)
    if j >= 0 and "}" in scan.cmd[scan.i + 1:j]:
        raise ValueError("a `}` between single quotes in a double-quoted ${ } span")
    return j
