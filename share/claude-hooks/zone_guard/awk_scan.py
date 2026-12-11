import re

# What separates awk tokens: blanks, a backslash-newline (the line goes on) and a `#` comment up to its newline.
_BLANK = re.compile(r"(?:[ \t\r]|\\\r?\n|#[^\n]*)*")
# One token: a newline (it ends a statement), a string literal with its backslash escapes, a name, a number, a
# two-character operator, or any other one character.
_TOKEN = re.compile(r"""(?P<nl>\n)|(?P<str>"(?:\\.|[^"\\\n])*")|(?P<name>[A-Za-z_]\w*)"""
                    r"""|(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"""
                    r"""|(?P<op>\|\||\|&|&&|>>|[<>!=+\-*/%^]=|\+\+|--|.)""", re.S)
# A regex literal: `/`, then escapes, bracket expressions (a `/` inside one does not end it) and other characters.
_REGEX = re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])*/?")
# Names after which an operand may still start, so a `/` after them opens a regex literal.
_KEYWORDS = frozenset("print printf return case do else in getline".split())
# Tokens a newline after them does not end the statement of.
_JOINS = frozenset((",", "{", "&&", "||", "do", "else"))


def _operand(kind, text):
    """True when the token ends an operand, so a `/` after it is division."""
    return (kind in ("str", "num", "regex") or (kind == "name" and text not in _KEYWORDS)
            or text in (")", "]", "++", "--"))


def awk_scan(text):
    """The tokens of the awk program `text`, read as awk: (kind, text, start, end, operand) each, kind one of nl, str,
    name, num, regex and op, start and end its span in `text`, operand True when it ends an operand. Blanks and
    comments are dropped, and so is a newline at the start or after a token in _JOINS, where awk reads on. A `/` is a
    regex literal where no operand stands before it, else division. An unclosed string's `"` is an op token."""
    toks, pos = [], 0
    while (pos := _BLANK.match(text, pos).end()) < len(text):
        last = toks[-1] if toks else None
        if text[pos] == "/" and not (last and last[4]):
            m, kind = _REGEX.match(text, pos), "regex"
        else:
            m = _TOKEN.match(text, pos)
            kind = m.lastgroup
        if kind != "nl" or (last and last[1] not in _JOINS):
            toks.append((kind, m[0], m.start(), m.end(), _operand(kind, m[0])))
        pos = m.end()
    return toks
