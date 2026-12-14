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


# What a backslash-newline may sit in, matched from the left: a single-quoted string and a `$'...'` string, where it
# is literal; a double-quoted string, where it joins; or an escaped pair outside quotes (`\\` then a newline is an
# escaped backslash, then a plain newline).
_PIECE = re.compile(r"""'[^']*'|\$'(?:\\.|[^\\'])*'|"(?:\\.|[^\\"])*"|\\.""", re.S)
_ESCAPED = re.compile(r"\\.", re.S)


def _unescape_newline(m):
    return "" if m[0] == "\\\n" else m[0]


def _join_lines(cmd):
    """`cmd` with each backslash-newline removed where the shell joins the two lines: outside quotes and inside
    double quotes."""
    return _PIECE.sub(lambda m: m[0] if m[0][0] in "'$" else _ESCAPED.sub(_unescape_newline, m[0]), cmd)


def tokens(cmd):
    """The words of the command line `cmd`, quotes removed: heredoc bodies and comments (drop_comments) are dropped,
    then a backslash-newline outside quotes or inside double quotes is removed, joining its lines as the shell does
    (`r\\<newline>m` reads as `rm`; one in '...' or $'...', or after an escaped backslash, stays), and each other
    newline reads as `;`. shlex groups a run of the characters ;&|<>() into one token; each `)` in such a run is cut
    out as a token of its own (`)>` gives `)`, `>`; `;)` gives `;`, `)`), so the redirects after a closing `)` are
    words of their own. `<(` and `>(` stay whole. A quoted empty word (`''`) stays a word, so the words after it keep
    their places. Raises ValueError for a line shlex cannot read: an unclosed quote, or a `$'...'` holding an escaped
    quote, which shlex does not model."""
    cmd = _join_lines(drop_comments(_strip_heredocs(cmd))).replace("\n", " ; ")
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    # re.split leaves an empty piece before or after a `)` at an edge of the run; only those pieces are dropped.
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
