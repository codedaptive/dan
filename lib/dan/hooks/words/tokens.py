import re
import shlex

from dan.hooks.words.drop_comments import drop_comments

_HEREDOC = re.compile(
    r"(?<!<)<<(?P<dash>-)?[ \t]*(?:\\(?=[A-Za-z_]))?(?P<quote>['\"]?)(?P<word>[A-Za-z_][A-Za-z0-9_]*)(?P=quote)[^\n]*\n"
    r"(?:.*?\n)??(?(dash)\t*)(?P=word)(?=\n|\Z)",
    re.S,
)
_TEXT = re.compile(r"\\.|\$\(\(|\$\(|.", re.S)
_CODE = re.compile(r"""\\.|'[^']*'|\$'(?:\\.|[^\\'])*'|\$\(\(|\(\(|\$['(]|\$\{(?=[^}]*[\s;&|()<>]\#)|.""", re.S)
_ARITHMETIC = re.compile(rf"\)\)|{_CODE.pattern}", re.S)
_COMMENT = re.compile(r"#[^\n]*")
_BACKTICK_COMMENT = re.compile(r"#[^\n`]*")
_DOUBTS = frozenset(("'", "$'", "${"))
_COMMENT_BREAKS = frozenset(" \t\n;&")
_DOUBT_BREAKS = frozenset((*"|()<>`", "$(", "))"))
_CLOSERS = {'"': '"', "`": "`", "$(": ")", "$((": "))", "((": "))"}


def _next_piece(cmd, i, span, before):
    """Read the piece after `before` at `i`. Arithmetic groups inherit the shift and `#` rules of their span.
    Return None for an unclosed quote, a `${ }` holding a word-initial `#`, or a `#` that bash reads as a comment
    and zsh may read as part of a word (right after one of `|()<>`, a `$(` or an opening backtick)."""
    closer, arithmetic = span
    if closer == '"':
        return _TEXT.match(cmd, i)
    if arithmetic:
        m = (_ARITHMETIC if closer == "))" else _CODE).match(cmd, i)
    elif cmd[i] == "#" and before in _DOUBT_BREAKS:
        return None
    elif cmd[i] == "#" and before in _COMMENT_BREAKS:
        return (_BACKTICK_COMMENT if closer == "`" else _COMMENT).match(cmd, i)
    else:
        m = _HEREDOC.match(cmd, i) or _CODE.match(cmd, i)
    return None if m[0] in _DOUBTS else m


def _nest(piece, closers):
    closer, arithmetic = closers[-1]
    if piece == closer:
        closers.pop()
    elif piece in _CLOSERS:
        end = _CLOSERS[piece]
        closers.append((end, end == "))"))
    elif piece == "(" and closer in (")", "))"):
        closers.append((")", arithmetic))


def _strip_heredocs(cmd):
    """`cmd` without the body of each here-doc whose `<<` is shell code: not in quotes or a comment, though a $( ) or
    backtick span in double quotes is code. In an arithmetic span `(( ))` or `$(( ))`, `<<` is a shift. From the
    first doubt, or from the start of an outermost span or quote that never closes, every later body stays."""
    bodies, sure, closers, before, i = [], 0, [("", False)], "\n", 0
    while i < len(cmd) and (m := _next_piece(cmd, i, closers[-1], before)):
        if m.re is _HEREDOC:
            bodies.append(m)
        _nest(m[0], closers)
        if len(closers) == 1:
            sure = len(bodies)
        if m[0] == "`" and closers[-1][0] != "`":
            before = ""
        elif m[0] != "\\\n":
            before = m[0]
        i = m.end()
    for m in reversed(bodies[:sure]):
        cmd = cmd[:cmd.index("\n", m.start())] + cmd[m.end():]
    return cmd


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


def tokens(cmd: str, neutral: bool = False, literal: bool = False) -> list[str]:
    """The words of the command line `cmd`, quotes removed: heredoc bodies and comments (drop_comments) are dropped,
    then a backslash-newline outside quotes or inside double quotes is removed, joining its lines as the shell does
    (`r\\<newline>m` reads as `rm`; one in '...' or $'...', or after an escaped backslash, stays), and each other
    newline outside quotes reads as `;`, while one inside '...', "..." or $'...' stays a newline in its word. shlex
    groups a run of the characters ;&|<>() into one token; each `)` in such a run is cut out as a token of its own
    (`)>` gives `)`, `>`; `;)` gives `;`, `)`), so the redirects after a closing `)` are words of their own. `<(` and
    `>(` stay whole. A quoted empty word (`''`) stays a word, so the words after it keep their places. Raises
    ValueError for a line shlex cannot read: an unclosed quote, or a `$'...'` holding an escaped quote, which shlex
    does not model. `neutral` masks all quoted and escaped pieces; `literal` masks single quotes, dollar-single
    quotes and escaped dollar signs and backticks outside double quotes."""
    cmd = _read_lines(drop_comments(_strip_heredocs(cmd)))
    if neutral:
        cmd = _PIECE.sub("x", cmd)
    elif literal:
        cmd = _PIECE.sub(lambda m: "x" if m[0].startswith(("'", "$'", "\\$", "\\`")) else m[0], cmd)
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|<>()")
    lx.whitespace_split = True
    lx.commenters = ""
    return [p for t in lx for p in ([q for q in re.split(r"(\))", t) if q] if re.fullmatch(r"[;&|<>()]+", t) else [t])]
