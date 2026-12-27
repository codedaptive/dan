import re

from dan.hooks.words.heredoc_bodies import heredoc_bodies

# A backslash-newline after `$` or `$(` in an unquoted here-doc body: bash joins it into a span opener there, which
# the body reader does not model.
_BODY_JOIN = re.compile(r"\$\(?\\\n")


def pending_bodies(scan, nested: bool) -> list[str] | None:
    """At a newline in code read by the SubstitutionScan `scan`: the spans of the bodies of the here-docs pending on
    its line whose delimiters are unquoted, and scan.i past the last delimiter line; None when none is pending.
    Raises ValueError when their line ended inside a quote, a body never ends, or an unquoted body joins a line into
    a span opener."""
    if not scan.heredocs:
        return None
    if any(scan.cmd.find("\n", at) != scan.i for at, *_ in scan.heredocs):
        raise ValueError("a here-doc's line ends inside a quote")
    bodies, after = heredoc_bodies(scan.cmd, scan.i, [h[1:] for h in scan.heredocs])
    if not nested:
        scan.bodies.extend((opener[0], start, end)
                           for opener, (start, end, _) in zip(scan.heredocs, bodies))
    scan.heredocs, found, scan.joins = [], [], False
    for start, end, literal in bodies:
        if not literal and _BODY_JOIN.search(scan.cmd, start, end):
            raise ValueError("a here-doc body joins a line into `$(`")
        scan.i = start
        found += [] if literal else scan.expansions(end, None, True)
    scan.i, scan.joins = after, True
    return found
