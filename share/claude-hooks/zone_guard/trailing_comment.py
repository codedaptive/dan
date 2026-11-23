import re

# A `#` at the start of the text or right after a space, tab, newline or shell operator character (`; & | ( ) < >`):
# every place bash and zsh may start a comment.
_COMMENT = re.compile(r"(?:^|[ \t\n;&|()<>])#")


def trailing_comment(cmd: str) -> bool:
    """True when `cmd` holds a `#` that may start a comment: at the start of the text or right after a space, tab,
    newline, `;`, `&`, `|`, `(`, `)`, `<` or `>`, whatever quotes, escapes, `$'...'`, `$(`, backticks, `${` or
    here-docs stand around it. check_command asks only about a line tokens() could not read, whose quoting the guard
    cannot trust, so a `#` that is really inside quotes counts too: that refuses more, never less."""
    return bool(_COMMENT.search(cmd))
