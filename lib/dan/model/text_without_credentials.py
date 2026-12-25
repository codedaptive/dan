"""Free text with every URL and scp remote in it rewritten by without_credentials; all other text is unchanged."""
from dan.model.scheme_start import scheme_start
from dan.model.without_credentials import without_credentials

_DELIMITERS = "\"'`<>"
_TRAILING = ".,);"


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


def _head_end(text: str, rest: int, next_start: int) -> int:
    end = _until(text, rest, len(text), "/")
    head = text[rest:end]
    port = head.partition(":")[2].rstrip(_TRAILING)
    if text[end:end + 1] == "/" or ":" not in head or "@" in head or (port.isascii() and port.isdigit()):
        return end
    at = text.find("@", end, next_start)
    return end if at < 0 else _until(text, at + 1, len(text), "/")


def _scp_start(piece: str) -> int:
    at = piece.rfind("@")
    first = colon = piece.find(":", 0, max(at, 0))
    if colon < 0:
        path = piece.find(":", at) + 1 if at >= 0 else 0
        return piece.rfind("/", 0, at) + 1 if 0 < path < len(piece) else -1
    while colon >= 0 and (colon == 0 or piece[colon - 1] in "/:"):
        colon = piece.find(":", colon + 1, at)
    return first if colon < 0 else max(piece.rfind("/", 0, colon), piece.rfind(":", 0, colon)) + 1


def _scrubbed_url(url: str, query: int) -> str:
    body = url.rstrip(_TRAILING)
    return without_credentials(body[:query]) + url[len(body):]


def _scrubbed_piece(piece: str, query: int) -> str:
    body = piece.rstrip(_TRAILING)
    start = _scp_start(body)
    if not 0 <= start <= query:
        return body[:query] + piece[len(body):]
    return body[:start] + without_credentials(body[start:]) + piece[len(body):]


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while position < len(text):
        end = _until(text, position, len(text), "")
        scrubbed.append(_scrubbed_piece(text[position:end], end - position) + text[end:end + 1])
        position = end + 1
    return "".join(scrubbed)


def _url_at(text: str, starts: list[int], index: int) -> tuple[str, int]:
    start = starts[index]
    rest = text.index("://", start) + 3
    head_end = _head_end(text, rest, _next_start(text, starts, index + 1, rest))
    limit = _next_start(text, starts, index + 1, head_end)
    clean = ":" not in text[rest:head_end] and "@" not in text[rest:head_end]
    query = _until(text, rest if clean else head_end, limit, "?#")
    end = _until(text, query, len(text), "") if text[query:query + 1] in ("?", "#") else query
    if not clean:
        return _scrubbed_url(text[start:end], end - start), end
    joiner = _until(text, head_end, query, ",;|)")
    if joiner >= query or text.find("@", joiner, end) < 0:
        return _scrubbed_url(text[start:end], query - start), end
    piece = _scrubbed_piece(text[joiner + 1:end], query - joiner - 1)
    return _scrubbed_url(text[start:joiner], joiner - start) + text[joiner] + piece, end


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
