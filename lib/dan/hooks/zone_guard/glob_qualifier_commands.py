import re

from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.words.shell_reader import ShellReader
from dan.hooks.words.span_end import span_end
from dan.hooks.zone_guard.glob_unread import GlobUnread

_RANGE = re.compile(r"<\d*-\d*>")
_BREAKS = frozenset(" \t\r\n;&|<>")
_SEPARATORS = frozenset("\n;&|")
_KEYWORDS = KEYWORDS | {"!", "{"}
_KEEPS_START = _KEYWORDS | {"", ")"}
_CLOSERS = {"(": ")", "[": "]", "{": "}", "<": ">"}
_PLAIN = re.compile(
    r"%[bc]|[-/F.@=p*%rwxAIERWXsStUG^MTNDn,]|[oO][nLlamcdN]|f[=+-]?[0-7?]+|[ugdY]\d+|[amc][Mwhmsd]?[-+]?\d+"
    r"|f[=+-][rwxstX]*|L[kKmMpPgGtT]?[-+]?\d+|l[-+]?\d+|\[[^]]*\]"
)
_DELIMITED = re.compile(r"([oO]?e|[fugP])(.)", re.S)
_MAY_RUN = re.compile(r"[e+$`]")
_EXPANSION = re.compile(r"[$`]")
_BRACES = re.compile(r"\{.*(?:,|\.\.).*\}", re.S)


def glob_qualifier_commands(cmd: str) -> list[str]:
    try:
        pieces = _pieces(ShellReader.lines(cmd))
    except ValueError as e:
        raise GlobUnread(str(e), []) from e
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
        m = ShellReader.PIECE.match(text, i) or _RANGE.match(text, i)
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
    except GlobUnread as e:
        if e.by_name or e.closable:
            raise
        return e.bodies


def _read_group(pieces, start, end, word):
    group = pieces[start + 1:end]
    raw = "".join(group)
    if end is None:
        raise GlobUnread(f"{word}({raw}", [])
    shown = f"{word}({raw})"
    return shown if raw.strip() else "", _bodies(shown, *_list_text(group))


def _list_text(group):
    if group[:2] == ["#", "q"]:
        group = group[2:]
    elif group[:1] == ["#"] or "(" in group or "|" in group:
        return "", ""
    braces = _BRACES.search("".join(p if len(p) == 1 else "x" for p in group))
    limit = braces.start() if braces else len(group)
    cut = next((i for i, p in enumerate(group[:limit]) if p.startswith("$'") and "\\" in p), limit)
    return "".join(map(_unquoted, group[:cut])), "".join(group[cut:])


def _bodies(shown, text, rest):
    bodies, i = [], 0
    while i < len(text) and text[i] != ":":
        if plain := _PLAIN.match(text, i):
            i = plain.end()
            continue
        m = _DELIMITED.match(text, i)
        if not m:
            if rest or _MAY_RUN.search(text, i):
                raise GlobUnread(shown, bodies, text.startswith(("+", "o+", "O+"), i),
                                 closable=_EXPANSION.match(text, i) is not None)
            return bodies
        end = text.find(_CLOSERS.get(m[2], m[2]), m.end())
        if end < 0:
            return _unclosed(shown, bodies, m, rest)
        if m[1].endswith("e"):
            bodies.append(text[m.end():end])
        i = end + 1
    if rest:
        raise GlobUnread(shown, bodies, closable=rest.startswith("$'") or bool(_MAY_RUN.search(rest)))
    return bodies


def _unclosed(shown, bodies, m, rest):
    expansion = _EXPANSION.search(m.string, m.start())
    if not expansion and not rest:
        return bodies
    before = m.string[m.start():expansion.start() if expansion else None]
    raise GlobUnread(shown, bodies, closable=not m[2].isalnum() or not re.search(r"\s", before))


def _unquoted(piece):
    if len(piece) == 1 or piece[0] == "`" or piece.startswith("$("):
        return piece
    if piece.startswith("$'"):
        return piece[2:-1]
    if piece[0] == "\\":
        return piece[1]
    return piece[1:-1] if piece[0] == "'" else re.sub(r'\\([$`"\\])', r"\1", piece[1:-1])
