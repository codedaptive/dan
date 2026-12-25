"""Free text with every URL and scp remote in it rewritten by without_credentials; all other text is unchanged."""
from dan.model.url_starts import url_starts
from dan.model.without_credentials import without_credentials

_DELIMITERS = "\"'`<>"
_TRAILING = ".,);"
_BREAKS = ":([{="


def _until(text: str, position: int, limit: int, stops: str) -> int:
    while position < limit and not text[position].isspace() and text[position] not in _DELIMITERS + stops:
        position += 1
    return position


def _next_start(text: str, starts: list[int], index: int, position: int) -> int:
    while index < len(starts) and starts[index] < position:
        index += 1
    return starts[index] if index < len(starts) else len(text)


def _at_before_space(text: str, position: int, limit: int) -> int:
    while position < limit and not text[position].isspace() and text[position] != "@":
        position += 1
    return position if position < limit and text[position] == "@" else -1


def _password_url_end(text: str, starts: list[int], index: int, head: str, head_end: int) -> int:
    end = _until(text, head_end, len(text), "")
    if "@" in text[head_end:end] or head.index(":") + 1 == end - head_end + len(head):
        return end
    port = head.partition(":")[2].rstrip(_TRAILING)
    limit = _next_start(text, starts, index + 1, end)
    if not port or (port.isascii() and port.isdigit()):
        at = _at_before_space(text, end, limit)
    else:
        at = text.find("@", end, limit)
    return end if at < 0 else _until(text, at + 1, len(text), "")


def _after_break(piece: str, end: int) -> int:
    return max(piece.rfind(mark, 0, end) for mark in _BREAKS) + 1


def _user_colon(piece: str, end: int) -> int:
    colon = piece.find(":", 0, end)
    while colon >= 0 and (colon == 0 or piece[colon - 1] in _BREAKS):
        colon = piece.find(":", colon + 1, end)
    return colon


def _remote_start(piece: str) -> int:
    at = piece.rfind("@")
    if at < 0:
        return -1
    start = _after_break(piece, piece.find("@"))
    if ":" in piece[:at]:
        colon = _user_colon(piece, at)
        return min(start, piece.index(":") if colon < 0 else _after_break(piece, colon))
    user, host = piece[start:at], piece[at + 1:]
    if ":" in host[:-1]:
        return start
    dropped = user and host[:1].isalnum() and not without_credentials(piece[start:]).startswith(user + "@")
    return start if dropped else -1


def _joins(piece: str) -> bool:
    body = piece.rstrip(_TRAILING)
    start = _remote_start(body)
    user, _, host = body.rpartition("@")
    if start < 0 or ":" in user:
        return start >= 0
    return body[start] not in "/~." and (":" in host or "/" not in host)


def _scrubbed_url(url: str) -> str:
    body = url.rstrip(_TRAILING)
    return without_credentials(body) + url[len(body):]


def _scrubbed_piece(piece: str) -> str:
    body = piece.rstrip(_TRAILING)
    start = _remote_start(body)
    return piece if start < 0 else body[:start] + without_credentials(body[start:]) + piece[len(body):]


def _piece_start(text: str, position: int, at: int) -> int:
    password = -1
    while (end := _until(text, position, at, "")) < at:
        if text[end].isspace():
            password = -1
        elif password < 0 and 0 <= _user_colon(text[position:end], end - position) < end - position - 1:
            password = position
        position = end + 1
    return position if password < 0 else password


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while (at := text.find("@", position)) >= 0:
        start = _piece_start(text, position, at)
        end = _until(text, at + 1, len(text), "")
        scrubbed += [text[position:start], _scrubbed_piece(text[start:end])]
        position = end
    return "".join(scrubbed) + text[position:]


def _joined_url(text: str, start: int, joiner: int, query: int, end: int, limit: int) -> tuple[str, int]:
    colon = _user_colon(text[joiner + 1:query], query - joiner - 1)
    if "@" not in text[joiner:end] and 0 <= colon < end - joiner - 2:
        at = _at_before_space(text, end, limit)
        if at >= 0:
            end = _until(text, at + 1, len(text), "")
            query = _until(text, at + 1, end, "?#")
    piece, dropped = text[joiner + 1:query], text[query:end]
    if not _joins(piece):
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
    limit = _next_start(text, starts, index + 1, head_end)
    query = _until(text, head_end if "@" in head else rest, limit, "?#")
    end = _until(text, query, len(text), "") if text[query:query + 1] in ("?", "#") else query
    joiner = query if "@" in head else _until(text, head_end, query, ",;|)")
    if joiner >= query:
        return _scrubbed_url(text[start:end]), end
    return _joined_url(text, start, joiner, query, end, _next_start(text, starts, index + 1, end))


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
