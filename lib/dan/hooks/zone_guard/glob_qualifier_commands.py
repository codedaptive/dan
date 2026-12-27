import re

from dan.hooks.words.drop_comments import drop_comments
from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.words.span_end import span_end
from dan.hooks.words.tokens import _PIECE, _read_lines, _strip_heredocs

_RANGE = re.compile(r"<\d*-\d*>")
_BREAKS = frozenset(" \t\r\n;&|<>")
_SEPARATORS = frozenset("\n;&|")
_KEYWORDS = KEYWORDS | {"!", "{"}
_KEEPS_START = _KEYWORDS | {"", ")"}
_CLOSERS = {"(": ")", "[": "]", "{": "}", "<": ">"}
_PLAIN = re.compile(
    r"%[bc]|[-/F.@=p*%rwxAIERWXsStUG^MTNDn,]|[oO][nLlamcdN]|f[=+-]?[0-7?]+|[ugdY]\d+|[amc][Mwhmsd]?[-+]?\d+"
    r"|L[kKmMpPgGtT]?[-+]?\d+|l[-+]?\d+|\[[^]]*\]"
)
_DELIMITED = re.compile(r"([oO]?e|[fugP])(.)", re.S)
_MAY_RUN = re.compile(r"[e+$`]")
_BRACES = re.compile(r"\{.*(?:,|\.\.).*\}", re.S)


def glob_qualifier_commands(cmd: str) -> list[str]:
    """The command text of each `e` form (`e:...:`, `oe:...:`, `Oe:...:`) in the zsh glob qualifier lists of the raw
    line `cmd`, in order, quotes removed. A list is an unquoted `( )` glued to the word before it; an array's
    `NAME=(`, a substitution, a subshell, `name()` and a group holding an unquoted `|` or `(` (a pattern) are not
    lists. A group glued to a keyword that starts a command (`if(true)`) is a list to zsh and a subshell to bash: it is
    read as both, and as a subshell alone when it is no list that can be read. As zsh reads it, a body ends at the first
    closing delimiter, a quoted one included. Raises ValueError holding the word for any other list that runs a command
    by name (`+name`) or that cannot be read."""
    pieces = _pieces(_read_lines(drop_comments(_strip_heredocs(cmd))))
    closes = _closes(pieces)
    closing = set(closes.values())
    found, word, start, i = [], "", True, 0
    while i < len(pieces):
        if pieces[i] != "(" or not _glued(pieces, i, word):
            word, start = _step(pieces, i, i in closing, word, start)
        elif start and word in _KEYWORDS:
            found += _keyword_bodies(pieces, i, closes.get(i), word)
            word = ""
        else:
            word, bodies = _read_group(pieces, i, closes.get(i), word)
            found += bodies
            i = closes[i]
        i += 1
    return found


def _step(pieces, i, closing, word, start):
    piece = pieces[i]
    if piece == "(":
        return "", pieces[i - 1:i] != ["="]
    if piece == ")":
        return piece if closing else "", True
    if piece in _SEPARATORS:
        return "", True
    if piece in _BREAKS:
        return "", word == "{" or start and word in _KEEPS_START
    return word + piece, start


def _pieces(text):
    out, i = [], 0
    while i < len(text):
        m = _PIECE.match(text, i) or _RANGE.match(text, i)
        end = m.end() if m else span_end(text, i) or i + 1
        out.append(text[i:end])
        i = end
    return out


def _closes(pieces):
    opened, closes = [], {}
    for i, piece in enumerate(pieces):
        if piece == "(":
            opened.append(i)
        elif piece == ")" and opened:
            closes[opened.pop()] = i
    return closes


def _glued(pieces, i, word):
    return bool(word) and pieces[i - 1] not in ("=", "$", "[") \
        and pieces[max(i - 2, 0):i] != ["$", "{"]


def _keyword_bodies(pieces, start, end, word):
    try:
        return _read_group(pieces, start, end, word)[1]
    except ValueError:
        return []


def _read_group(pieces, start, end, word):
    group = pieces[start + 1:end]
    raw = "".join(group)
    if end is None:
        raise ValueError(f"{word}({raw}")
    shown = f"{word}({raw})"
    return shown if raw.strip() else "", _bodies(_list_text(group, shown), shown)


def _list_text(group, shown):
    extended = group[:2] == ["#", "q"]
    if not extended and (group[:1] == ["#"] or "(" in group or "|" in group):
        return ""
    if _BRACES.search("".join(p if len(p) == 1 else "x" for p in group)):
        raise ValueError(shown)
    return "".join(_unquoted(p, shown) for p in group[2 * extended:])


def _bodies(text, shown):
    bodies, i = [], 0
    while i < len(text) and text[i] != ":":
        if plain := _PLAIN.match(text, i):
            i = plain.end()
            continue
        m = _DELIMITED.match(text, i)
        end = text.find(_CLOSERS.get(m[2], m[2]), m.end()) if m else -1
        if end < 0:
            if _MAY_RUN.search(text, i):
                raise ValueError(shown)
            break
        if m[1].endswith("e"):
            bodies.append(text[m.end():end])
        i = end + 1
    return bodies


def _unquoted(piece, shown):
    if len(piece) == 1 or piece[0] == "`" or piece.startswith("$("):
        return piece
    if piece.startswith("$'"):
        if "\\" in piece:
            raise ValueError(shown)
        return piece[2:-1]
    if piece[0] == "\\":
        return piece[1]
    return piece[1:-1] if piece[0] == "'" else re.sub(r'\\([$`"\\])', r"\1", piece[1:-1])
