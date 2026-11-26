# Where the scan stops, by quote state: each opens text (arithmetic, ANSI-C quoting, a here-doc) in which bash and
# zsh may read a `#` differently from a plain word, and which the scan does not model.
_STOPS = {"": ("((", "$'", "$[", "<<"), '"': (), "'": ()}
# The spans copied whole outside single quotes: (start, nested opener, closer, what makes the end unsure). A span
# holding an unsure form, or one that never closes, stops the scan.
_SPANS = (
    # A backtick span ends at the next backtick; a quote, backslash, `#`, `$(` or `<<` in it is unsure.
    ("`", "`", "`", ("'", '"', "\\", "#", "$(", "<<")),
    # The shells parse a backtick, `${` or a quote inside `$(` on their own, so a `)` in one does not close it.
    ("$(", "(", ")", ("'", '"', "\\", "#", "`", "${", "<<")),
    # Inside `${...}` these change where the two shells find the closing `}`.
    ("${", "${", "}", ("'", '"', "`", "\\", "$(", "$'")),
)
# An unquoted, unescaped one of these puts the next character at a word start. `| ( ) < >` are left out: right
# after them zsh's extendedglob reads `#` as glob syntax, not as a comment.
_WORD_BREAKS = frozenset(" \t\n;&")


def drop_comments(cmd: str) -> str:
    """`cmd` without the comments that both bash and zsh read as comments. When the scan reaches anything it does not
    model, it stops dropping and returns the rest of `cmd` unchanged, so a command is never dropped as a comment.

    A `#` starts a comment outside quotes at a word start: the start of the text, or right after an unquoted,
    unescaped space, tab, newline, `;` or `&`. It runs to the end of its line and the newline stays, so the next line
    is still a command. A backslash outside single quotes is copied with the next character. Outside single quotes
    these spans are copied whole and the scan goes on after them, not at a word start:
    - a backtick, up to the next backtick, unless the span holds a quote, a backslash, a `#`, `$(` or `<<`;
    - `$(`, up to the `)` that closes it, counting `(` and `)` (so `$((...))` too), unless the span holds a quote,
      a backslash, a `#`, a backtick, `${` or `<<`;
    - `${`, up to its matching `}` (nested `${` counted), unless the span holds a quote, a backtick, a backslash,
      `$(` or `$'`.
    So `$#`, `${#x}`, `${x:- #}`, `a#b`, `'#'`, `"#"` and `x|#y` are not comments, and in ``echo `date` # c`` the
    `# c` is dropped.

    The scan stops at `<<`, `((`, `$'` or `$[` outside quotes, and at a span above that holds an unsure form or never
    closes. There the rest of `cmd` is kept as written, a trailing comment included; if that comment holds an
    unbalanced quote, tokens() raises and, outside packages_only, the guard refuses the line (check_command). A line
    with no `#` that trailing_comment counts is refused too, outside packages_only; under packages_only any line
    passes when tokens() raises (its command substitutions are still judged, check_command)."""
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
    """The end of the piece of `cmd` at i that the scan copies as text (an escaped pair, a whole span from _SPANS or
    one character), read in the quote state `quote`; -1 where the scan stops."""
    if cmd[i] == "\\" and quote != "'":
        return i + 2
    if cmd.startswith(_STOPS[quote], i):
        return -1
    if quote != "'":
        for start, opener, closer, unsure in _SPANS:
            if cmd.startswith(start, i):
                return _span_end(cmd, i + len(start), opener, closer, unsure)
    return i + 1


def _span_end(cmd, j0, opener, closer, unsure):
    """The index just past the `closer` that closes a span whose start ends at j0, counting nested `opener`s (the
    closer is matched first, so a backtick span ends at the next backtick); -1 when the span holds one of `unsure`
    or never closes."""
    depth = 1
    for j in range(j0, len(cmd)):
        if cmd.startswith(unsure, j):
            return -1
        if cmd[j] == closer:
            depth -= 1
            if not depth:
                return j + 1
        depth += cmd.startswith(opener, j)
    return -1
