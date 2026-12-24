import re
import shlex

from dan.hooks.words.drop_comments import drop_comments

# ---------------------------------------------------------------- shell parsing

# A here-doc: `<<` or `<<-` (the group dash), blanks, its delimiter (the group word) bare, quoted (the group quote) or
# after a backslash (`<<\EOF`), the rest of that line, then the body up to the first line that is exactly the
# delimiter, or for `<<-` tabs and then the delimiter: blanks around it do not end the body in bash or zsh. The
# lookahead keeps `<<\'EOF'` out: there the quote is a word.
_HEREDOC = re.compile(
    r"<<(?P<dash>-)?[ \t]*(?:\\(?=[A-Za-z_]))?(?P<quote>['\"]?)(?P<word>[A-Za-z_][A-Za-z0-9_]*)(?P=quote)[^\n]*\n"
    r"(?:.*?\n)??(?(dash)\t*)(?P=word)(?=\n|\Z)",
    re.S,
)


def _strip_heredocs(cmd):
    return _HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], cmd)


_ESCAPED = re.compile(r"(?:\\\\)+|\\.", re.S)
_PIECE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|""" + _ESCAPED.pattern, re.S)


def _unescape_newline(m):
    return "" if m[0] == "\\\n" else m[0]


def _join_lines(cmd):
    """`cmd` with each backslash-newline removed where the shell joins the two lines: outside quotes and inside
    double quotes."""
    return _PIECE.sub(lambda m: m[0] if m[0][0] in "'$" else _ESCAPED.sub(_unescape_newline, m[0]), cmd)


_BEFORE_DOLLAR = re.compile(r"(?:''|\"\")*\$")


def _double_trailing_run(piece: str) -> str:
    """The quoted `piece` with the run of backslashes just inside its closing quote doubled."""
    body = piece[1:-1]
    run = len(body) - len(body.rstrip("\\"))
    return piece[0] + body + "\\" * run + piece[-1]


def _protect_backslashes(m: re.Match[str]) -> str:
    r"""Keep every backslash shlex would leave before a `$` (empty quote pairs between are skipped) as an escaped
    pair, so shell_value reads it as a backslash and the `$` as live: a run of two or more outside quotes, and the
    trailing run of a single- or double-quoted piece. A `\$` itself stays one escaped dollar.

    _ESCAPED groups backslash pairs. For an odd run the last backslash belongs to the next `\$` match.
    """
    piece = m[0]
    before_dollar = _BEFORE_DOLLAR.match(m.string, m.end())
    if piece.startswith('"'):
        piece = _ESCAPED.sub(_protect_backslashes, piece)
    if piece[0] in "'\"" and before_dollar:
        return _double_trailing_run(piece)
    if piece.startswith("\\\\"):
        if before_dollar:
            return piece * 2
        if m.string.startswith(r"\$", m.end()):
            return piece * 2 + "\\"
    return piece


def tokens(cmd: str) -> list[str]:
    """The words of the command line `cmd`, quotes removed: heredoc bodies and comments (drop_comments) are dropped,
    then a backslash-newline outside quotes or inside double quotes is removed, joining its lines as the shell does
    (`r\\<newline>m` reads as `rm`; one in '...' or $'...', or after an escaped backslash, stays), and each other
    newline reads as `;`. Each backslash the shell keeps before a `$` (a run of two or more outside quotes, or the
    trailing run of a quoted piece) reaches the token as an escaped pair, so shell_value can tell a kept backslash
    from an escaped dollar (_protect_backslashes).
    shlex groups a run of the characters ;&|<>() into one token; each `)` in such a run is cut
    out as a token of its own (`)>` gives `)`, `>`; `;)` gives `;`, `)`), so the redirects after a closing `)` are
    words of their own. `<(` and `>(` stay whole. A quoted empty word (`''`) stays a word, so the words after it keep
    their places. Raises ValueError for a line shlex cannot read: an unclosed quote, or a `$'...'` holding an escaped
    quote, which shlex does not model."""
    cmd = _join_lines(drop_comments(_strip_heredocs(cmd))).replace("\n", " ; ")
    cmd = _PIECE.sub(_protect_backslashes, cmd)
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
