import re

# A `#` at the start of the text or right after a space, tab, newline, shell operator character (`; & | ( ) < >`)
# or a backtick: every place bash starts a word, and so may start a comment.
_COMMENT = re.compile(r"(?:^|[ \t\n;&|()<>`])#")


def trailing_comment(cmd: str) -> bool:
    """True when `cmd` holds a `#` that may start a comment: at the start of the text or right after a space, tab,
    newline, `;`, `&`, `|`, `(`, `)`, `<`, `>` or a backtick, whatever quotes, escapes, `$'...'`, `$(`, `${` or
    here-docs stand around it. check_command asks only about a line tokens() could not read, whose quoting the guard
    cannot trust, so a `#` that is really inside quotes counts too: that refuses more, never less."""
    return bool(_COMMENT.search(cmd))
