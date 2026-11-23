# Where the scan stops, by quote state: each opens text (command substitution, arithmetic, ANSI-C quoting, a
# here-doc) in which bash and zsh may read a `#` differently from a plain word, and which the scan does not model.
_STOPS = {"": ("`", "$(", "((", "$'", "$[", "<<"), '"': ("`", "$("), "'": ()}
# Inside `${...}` these change where the two shells find the closing `}`, so a span holding one stops the scan.
_UNSURE_IN_BRACE = ("'", '"', "`", "\\", "$(", "$'")
# An unquoted, unescaped one of these puts the next character at a word start. `| ( ) < >` are left out: right
# after them zsh's extendedglob reads `#` as glob syntax, not as a comment.
_WORD_BREAKS = frozenset(" \t\n;&")


def drop_comments(cmd: str) -> str:
    """`cmd` without the comments that both bash and zsh read as comments. When the scan reaches anything it does not
    model, it stops dropping and returns the rest of `cmd` unchanged: a comment kept only makes the guard judge more
    of the line (or fail open in tokens), while a command dropped as a comment would let a write go unjudged.

    A `#` starts a comment outside quotes at a word start: the start of the text, or right after an unquoted,
    unescaped space, tab, newline, `;` or `&`. It runs to the end of its line and the newline stays, so the next line
    is still a command. A backslash outside single quotes is copied with the next character. The scan stops at a
    backtick, `$(` (so `$((`), `((`, `$'`, `$[` or `<<` outside quotes, and at a backtick or `$(` inside double
    quotes. A `${` outside single quotes is copied whole up to its matching `}` (nested `${` counted), unless the span
    holds a quote, a backtick, a backslash, `$(` or `$'`, or never closes: then the scan stops. So `$#`, `${#x}`,
    `${x:- #}`, `a#b`, `'#'`, `"#"` and `x|#y` are not comments."""
    out, quote, i, word_start = [], "", 0, True
    while i < len(cmd):
        # word_start is only ever set outside quotes, so this `#` is unquoted.
        if word_start and cmd[i] == "#":
            end = cmd.find("\n", i)
            i = end if end >= 0 else len(cmd)
            continue
        end = _piece_end(cmd, i, quote)
        if end < 0:
            break
        piece = cmd[i:end]
        if piece in ("'", '"') and quote in ("", piece):
            quote = "" if quote else piece
        out.append(piece)
        word_start = not quote and piece in _WORD_BREAKS
        i = end
    return "".join(out) + cmd[i:]


def _piece_end(cmd, i, quote):
    """The end of the piece of `cmd` at i that the scan copies as text (an escaped pair, a whole `${...}` or one
    character), read in the quote state `quote`; -1 where the scan stops."""
    if cmd[i] == "\\" and quote != "'":
        return i + 2
    if cmd.startswith(_STOPS[quote], i):
        return -1
    if quote != "'" and cmd.startswith("${", i):
        return _brace_end(cmd, i)
    return i + 1


def _brace_end(cmd, i):
    """The index just past the `}` that closes the `${` at i, counting nested `${`; -1 when the span holds one of
    _UNSURE_IN_BRACE or never closes."""
    depth = 0
    for j in range(i, len(cmd)):
        if cmd.startswith(_UNSURE_IN_BRACE, j):
            return -1
        depth += cmd.startswith("${", j)
        if cmd[j] == "}":
            depth -= 1
            if not depth:
                return j + 1
    return -1
