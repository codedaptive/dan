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


_PIECE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|\\.""", re.S)
_PIECE_OR_NEWLINE = re.compile(rf"{_PIECE.pattern}|\n", re.S)
_ESCAPED = re.compile(r"\\.", re.S)


def _unescape_newline(m):
    return "" if m[0] == "\\\n" else m[0]


def _read_piece(m):
    if m[0] == "\n":
        return " ; "
    return m[0] if m[0][0] in "'$" else _ESCAPED.sub(_unescape_newline, m[0])


def _read_lines(cmd):
    """`cmd` with each backslash-newline removed where the shell joins the two lines (outside quotes and inside double
    quotes), and each other newline outside quotes made ` ; `."""
    return _PIECE_OR_NEWLINE.sub(_read_piece, cmd)


def tokens(cmd: str, neutral: bool = False) -> list[str]:
    """The words of the command line `cmd`, quotes removed: heredoc bodies and comments (drop_comments) are dropped,
    then a backslash-newline outside quotes or inside double quotes is removed, joining its lines as the shell does
    (`r\\<newline>m` reads as `rm`; one in '...' or $'...', or after an escaped backslash, stays), and each other
    newline outside quotes reads as `;`, while one inside '...', "..." or $'...' stays a newline in its word. shlex
    groups a run of the characters ;&|<>() into one token; each `)` in such a run is cut out as a token of its own
    (`)>` gives `)`, `>`; `;)` gives `;`, `)`), so the redirects after a closing `)` are words of their own. `<(` and
    `>(` stay whole. A quoted empty word (`''`) stays a word, so the words after it keep their places. Raises
    ValueError for a line shlex cannot read: an unclosed quote, or a `$'...'` holding an escaped quote, which shlex
    does not model."""
    cmd = _read_lines(drop_comments(_strip_heredocs(cmd)))
    if neutral:
        cmd = _PIECE.sub("x", cmd)
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
