from dan.hooks.words.substitution_scan import SubstitutionScan


def substitutions(cmd: str) -> list[str]:
    """The inner command text of each outermost command substitution in the raw line `cmd`, in order: `$( )` and
    backtick spans, unquoted, inside words, inside double quotes or inside `${ }`. None are found inside '...' or
    $'...', in a comment (a `#` at a word start outside quotes, the start of a $( ) span included, to the newline) or
    in the body of a here-doc with a quoted delimiter; an unquoted-delimiter body is scanned as if inside double
    quotes. `$((` and `((` are arithmetic, not spans, but the spans inside them are found; one whose `)` brings it
    from depth 2 to 1 without another `)` after is read as `$(` or `(` instead, as bash and zsh read it. A
    backslash-newline after `$`, `<` or `(` is joined first, as bash joins `$\\<newline>(` into `$(`. A backtick
    span's text has the backslash removed before $ ` \\ (and before " inside double quotes), so an escaped nested
    backtick is a span of the inner text. Raises ValueError for a span that never closes, a `${ }` in double
    quotes with a `}` between two `'`, a $( ) span running `case` where a command starts (its `)` patterns are not
    modelled), and a `<<` outside arithmetic that ShellReader.HEREDOC cannot place or whose line ends inside a quote."""
    return SubstitutionScan(cmd).code(nested=False)
