import re
import shlex

from dan.hooks.words.doubtful_opener import doubtful_opener
from dan.hooks.words.drop_comments import drop_comments

_HEREDOC = re.compile(
    r"(?<!<)<<(?P<dash>-)?[ \t]*(?:\\(?=[A-Za-z_]))?(?P<quote>['\"]?)(?P<word>[A-Za-z_][A-Za-z0-9_]*)(?P=quote)[^\n]*\n"
    r"(?:.*?\n)??(?(dash)\t*)(?P=word)(?=\n|\Z)",
    re.S,
)
_TEXT = re.compile(r'\\.|\$\(\(|\$\(|(?P<doubt>\$\{(?![^"{}\\]*\}))|.', re.S)
_CODE = re.compile(
    r"\\.|'[^']*'|\$'(?:\\.|[^\\'])*'|\$?\(\("
    r"|(?P<doubt>\$?'|\$\{(?=[^}]*[\s;&|()<>]\#))|\$[({\[]|.", re.S,
)
_ARITHMETIC = re.compile(rf"\)\)|{_CODE.pattern}", re.S)
_COMMENT = re.compile(r"#[^\n]*")
_BACKTICK_COMMENT = re.compile(r"#[^\n`]*")
_COMMENT_BREAKS = frozenset(" \t\n;&")
_DOUBT_BREAKS = frozenset((*"|()<>`", "$(", "))"))
_CLOSERS = {'"': '"', "`": "`", "$(": ")", "$((": "))", "((": "))", "$[": "]", "${": "}"}
_NESTED = {"(": (")", "))", "}", "]"), "[": ("]",), "{": ("}",)}
_WORD_STARTS = " \t\n;&|()<>`"
_WORD_BREAKS = frozenset((*_WORD_STARTS, "$("))
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _join_opener(cmd, i):
    for pos in (i, i + 1):
        if not cmd.startswith(("$", "("), pos):
            break
        while cmd.startswith("\\\n", pos + 1):
            cmd = cmd[:pos + 1] + cmd[pos + 3:]
    return cmd


def _code_piece(cmd, i, closer, before, word):
    if cmd[i] == "#":
        if before in _DOUBT_BREAKS:
            return None
        if before in _COMMENT_BREAKS:
            return (_BACKTICK_COMMENT if closer == "`" else _COMMENT).match(cmd, i)
    if cmd[i] == "[" and _NAME.fullmatch(word):
        return None
    if cmd[i] == "(" and word.endswith("="):
        return None
    if m := _HEREDOC.match(cmd, i):
        return None if doubtful_opener(cmd, m, closer) else m
    return _CODE.match(cmd, i)


def _next_piece(cmd, i, span, before, word):
    """Stop on ambiguous quotes or comments, including a double-quoted `${` without a simple closing `}`.
    Outside protected spans, also stop on a possible subscript, array assignment or uncertain here-doc opener."""
    closer, protected = span
    if closer == '"':
        m = _TEXT.match(cmd, i)
    elif not protected:
        m = _code_piece(cmd, i, closer, before, word)
    elif closer != "))" and cmd[i] == "#" and before[-1:] in _WORD_STARTS:
        return None
    else:
        m = (_ARITHMETIC if closer == "))" else _CODE).match(cmd, i)
    return None if m is None or m.lastgroup == "doubt" else m


def _nest(piece, closers):
    closer, protected = closers[-1]
    if piece == closer:
        closers.pop()
    elif piece in _CLOSERS:
        end = _CLOSERS[piece]
        closers.append((end, end in ("))", "]", "}")))
    elif closer in _NESTED.get(piece, ()):
        closers.append((_NESTED[piece][0], protected))


def _strip_heredocs(cmd):
    """Cut bodies only where `<<` is shell code, not quoted text, comments, arithmetic or parameter spans.
    Keep every later body on doubt about quotes, comments, subscripts, arrays, delimiters or opener tails,
    or when an outer span stays open."""
    bodies, sure, closers, before, word, i = [], 0, [("", False)], "\n", "", 0
    while i < len(cmd):
        if not closers[-1][1]:
            cmd = _join_opener(cmd, i)
        m = _next_piece(cmd, i, closers[-1], before, word)
        if m is None:
            break
        if m.re is _HEREDOC:
            bodies.append(m)
        piece = m[0]
        _nest(piece, closers)
        if len(closers) == 1:
            sure = len(bodies)
        i = m.end()
        if piece == "\\\n":
            continue
        before = "" if piece == "`" and closers[-1][0] != "`" else piece
        if piece in _WORD_BREAKS:
            word = ""
        else:
            word += piece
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
    """The words of `cmd`, quotes removed. Join split openers before dropping known here-doc bodies, so `<<`
    in arithmetic or parameter spans cannot hide later commands. Drop comments, then remove remaining
    backslash-newlines outside quotes or inside double quotes, joining lines as the shell does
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
