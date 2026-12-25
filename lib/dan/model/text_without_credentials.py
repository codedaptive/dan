"""Free text with every URL and scp remote in it rewritten by without_credentials; all other text is unchanged."""
from dan.model.scheme_start import scheme_start
from dan.model.without_credentials import without_credentials

_DELIMITERS = "\"'`<>"
_TRAILING = ".,);"
_BREAKS = "/:([{,;|="


def _until(text: str, position: int, limit: int, stops: str) -> int:
    while position < limit and not text[position].isspace() and text[position] not in _DELIMITERS + stops:
        position += 1
    return position


def _url_starts(text: str) -> list[int]:
    starts = []
    separator = text.find("://")
    while separator >= 0:
        start = scheme_start(text, separator)
        if start >= 0:
            starts.append(start)
        separator = text.find("://", separator + 3)
    return starts


def _next_start(text: str, starts: list[int], index: int, position: int) -> int:
    while index < len(starts) and starts[index] < position:
        index += 1
    return starts[index] if index < len(starts) else len(text)


def _password_url_end(text: str, starts: list[int], index: int, head: str, head_end: int) -> int:
    end = _until(text, head_end, len(text), "")
    port = head.partition(":")[2].rstrip(_TRAILING)
    if "@" in text[head_end:end] or not port or (port.isascii() and port.isdigit()):
        return end
    at = text.find("@", end, _next_start(text, starts, index + 1, end))
    return end if at < 0 else _until(text, at + 1, len(text), "")


def _after_break(piece: str, end: int) -> int:
    return max(piece.rfind(mark, 0, end) for mark in _BREAKS) + 1


def _remote_start(piece: str) -> int:
    at = piece.rfind("@")
    first = colon = piece.find(":", 0, max(at, 0))
    if colon < 0:
        path = piece.find(":", at) + 1 if at >= 0 else 0
        return _after_break(piece, piece.find("@")) if 0 < path < len(piece) else -1
    while colon >= 0 and (colon == 0 or piece[colon - 1] in _BREAKS):
        colon = piece.find(":", colon + 1, at)
    start = first if colon < 0 else _after_break(piece, colon)
    return min(start, _after_break(piece, piece.find("@")))


def _scrubbed_url(url: str) -> str:
    body = url.rstrip(_TRAILING)
    return without_credentials(body) + url[len(body):]


def _scrubbed_piece(piece: str) -> str:
    body = piece.rstrip(_TRAILING)
    start = _remote_start(body)
    return piece if start < 0 else body[:start] + without_credentials(body[start:]) + piece[len(body):]


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while position < len(text):
        end = _until(text, position, len(text), "")
        scrubbed.append(_scrubbed_piece(text[position:end]) + text[end:end + 1])
        position = end + 1
    return "".join(scrubbed)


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
    if joiner < query and 0 <= _remote_start(text[joiner + 1:end].rstrip(_TRAILING)) < query - joiner:
        return _scrubbed_url(text[start:joiner]) + text[joiner] + _scrubbed_piece(text[joiner + 1:end]), end
    return _scrubbed_url(text[start:end]), end


def text_without_credentials(text: str) -> str:
    starts = _url_starts(text)
    scrubbed = []
    position = 0
    for index, start in enumerate(starts):
        if start >= position:
            url, end = _url_at(text, starts, index)
            scrubbed += [_scrubbed_words(text[position:start]), url]
            position = end
    return "".join(scrubbed) + _scrubbed_words(text[position:])
