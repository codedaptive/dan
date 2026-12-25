"""Free text with every URL and every remote holding an "@" shown without credentials, and every path without its query.

All other text is unchanged.
"""
from dan.model.next_start import next_start
from dan.model.opens_password import opens_password
from dan.model.path_start import path_start
from dan.model.query_marks import QUERY_MARKS
from dan.model.remote_start import remote_start
from dan.model.url_starts import url_starts
from dan.model.without_credentials import without_credentials
from dan.model.without_query import without_query

_DELIMITERS = "\"'`<>"
_TRAILING = ".,);"


def _until(text: str, position: int, limit: int, stops: str) -> int:
    while position < limit and not text[position].isspace() and text[position] not in _DELIMITERS + stops:
        position += 1
    return position


def _at_before_space(text: str, position: int, limit: int) -> int:
    while position < limit and not text[position].isspace() and text[position] != "@":
        position += 1
    return position if position < limit and text[position] == "@" else -1


def _password_url_end(text: str, starts: list[int], index: int, head: str, head_end: int) -> int:
    end = _until(text, head_end, len(text), "")
    if "@" in text[head_end:end]:
        return end
    port = head.partition(":")[2].rstrip(_TRAILING)
    limit = next_start(text, starts, index + 1, end)
    if not port or (port.isascii() and port.isdigit()):
        at = _at_before_space(text, end, limit)
    else:
        at = text.find("@", end, limit)
    return end if at < 0 else _until(text, at + 1, len(text), "")


def _joins(piece: str) -> bool:
    body = piece.rstrip(_TRAILING)
    start = remote_start(body)
    user, _, host = body.rpartition("@")
    if start < 0 or ":" in user:
        return start >= 0
    return ":" in host or "/" not in host


def _scrubbed_url(url: str) -> str:
    body = url.rstrip(_TRAILING)
    return without_credentials(body) + url[len(body):]


def _scrubbed_piece(piece: str) -> str:
    body = piece.rstrip(_TRAILING)
    starts = [start for start in (path_start(body), remote_start(body)) if start >= 0]
    if not starts:
        return piece
    start = min(starts)
    return body[:start] + without_credentials(body[start:]) + piece[len(body):]


def _scrubbed_paths(text: str) -> str:
    scrubbed = []
    position = 0
    while position < len(text):
        end = _until(text, position, len(text), "")
        word = text[position:end]
        body = word.rstrip(_TRAILING)
        start = path_start(body)
        shown = word if start < 0 else body[:start] + without_query(body[start:]) + word[len(body):]
        scrubbed += [shown, text[end:end + 1]]
        position = end + 1
    return "".join(scrubbed)


def _piece_start(text: str, position: int, at: int) -> int:
    password = -1
    while (end := _until(text, position, at, "")) < at:
        if text[end].isspace():
            password = -1
        elif password < 0 and opens_password(text[position:end], end - position):
            password = position
        position = end + 1
    return position if password < 0 else password


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while (at := text.find("@", position)) >= 0:
        start = _piece_start(text, position, at)
        end = _until(text, at + 1, len(text), "")
        scrubbed += [_scrubbed_paths(text[position:start]), _scrubbed_piece(text[start:end])]
        position = end
    return "".join(scrubbed) + _scrubbed_paths(text[position:])


def _joined_url(text: str, start: int, joiner: int, query: int, end: int, limit: int) -> tuple[str, int]:
    if "@" not in text[joiner:end] and opens_password(text[joiner + 1:end], query - joiner - 1):
        at = _at_before_space(text, end, limit)
        if at >= 0:
            end = _until(text, at + 1, len(text), "")
            query = _until(text, at + 1, end, QUERY_MARKS)
    piece, dropped = text[joiner + 1:query], text[query:end]
    if ":" in text[start:joiner].partition("://")[2] or not _joins(piece):
        return _scrubbed_url(text[start:end]), end
    trailing = dropped[len(dropped.rstrip(_TRAILING)):]
    return _scrubbed_url(text[start:joiner]) + text[joiner] + _scrubbed_piece(piece) + trailing, end


def _url_at(text: str, starts: list[int], index: int) -> tuple[str, int]:
    start = starts[index]
    rest = text.index("://", start) + 3
    head_end = _until(text, rest, len(text), "/")
    head = text[rest:head_end]
    if ":" in head and "@" not in head:
        end = _password_url_end(text, starts, index, head, head_end)
        return _scrubbed_url(text[start:end]), end
    limit = next_start(text, starts, index + 1, head_end)
    query = _until(text, head_end if "@" in head else rest, limit, QUERY_MARKS)
    end = _until(text, query, len(text), "") if text[query:query + 1] in tuple(QUERY_MARKS) else query
    joiner = query if "@" in head else _until(text, head_end, query, ",;|)")
    if joiner >= query:
        return _scrubbed_url(text[start:end]), end
    return _joined_url(text, start, joiner, query, end, next_start(text, starts, index + 1, end))


def text_without_credentials(text: str) -> str:
    starts = url_starts(text)
    scrubbed = []
    position = 0
    for index, start in enumerate(starts):
        if start >= position:
            url, end = _url_at(text, starts, index)
            scrubbed += [_scrubbed_words(text[position:start]), url]
            position = end
    return "".join(scrubbed) + _scrubbed_words(text[position:])
