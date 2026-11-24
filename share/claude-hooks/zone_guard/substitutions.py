from zone_guard.substitution_scan import SubstitutionScan


def substitutions(cmd: str) -> list[str]:
    """The inner command text of each outermost command substitution in the raw line `cmd`, in order: `$( )` and
    backtick spans, unquoted, inside words or inside double quotes. None are found inside '...' or $'...', in a
    comment (a `#` at a word start outside quotes, to the newline) or in the body of a here-doc with a quoted
    delimiter; an unquoted-delimiter body is scanned as if inside double quotes. `$((` is arithmetic: not a span
    itself, but the spans inside it are found. A backtick span's text has the backslash removed before $ ` \\ (and
    before " inside double quotes), so an escaped nested backtick is a span of the inner text. Raises ValueError for
    a span that never closes, a $( ) span holding a `case` word (its `)` patterns are not modelled), and a
    here-doc it cannot place: one with no closing delimiter line, or whose line ends inside a quote."""
    return SubstitutionScan(cmd).code(nested=False)
