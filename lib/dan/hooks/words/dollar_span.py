from dan.hooks.words.arithmetic_span import arithmetic_span


def dollar_span(scan, dq: bool, subshell: bool = False) -> list[str]:
    """The spans of the `$( )` or `$(( ))` at scan.i of the SubstitutionScan `scan` (in double quotes when `dq`), and
    scan.i past it: a `$((` is read as arithmetic first, unless `subshell`, and as `$(` and a subshell when its parens
    say so. A read that joined no line is kept in scan.reads, so reading the same place again costs nothing: under the
    here-docs pending before it when it read a newline in code, where their bodies start, and under any otherwise."""
    place = (scan.i, dq, subshell, scan.joins)
    found = _recall(scan, place)
    if found is not None:
        return found
    held, newlines, cuts, start = scan.heredocs[:], scan.newlines, scan.reads.cuts, scan.i + 2
    if not subshell and scan.cmd.startswith("(", start):
        found = arithmetic_span(scan, start + 1, dq)
    if found is None:
        scan.i = start
        scan.code(nested=True)
        found = [scan.cmd[start:scan.i - 1]]
    if scan.reads.cuts != cuts:
        return found
    if scan.newlines == newlines:
        scan.reads.keep(len(scan.cmd), place, None, (found, scan.i, scan.heredocs[len(held):], scan.joins))
    else:
        scan.reads.keep(len(scan.cmd), place, held, (found, scan.i, scan.heredocs, scan.joins))
    return found


def _recall(scan, place) -> list[str] | None:
    """The spans kept for `place`, with `scan` left as that read left it, or None when none is kept."""
    kept = scan.reads.recall(len(scan.cmd), place, None)
    if kept is not None:
        found, scan.i, added, scan.joins = kept
        scan.heredocs += added
        return found
    kept = scan.reads.recall(len(scan.cmd), place, scan.heredocs)
    if kept is None:
        return None
    found, scan.i, scan.heredocs, scan.joins = kept
    scan.newlines += 1
    return found
