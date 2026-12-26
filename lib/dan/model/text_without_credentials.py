from dan.model.next_start import next_start
from dan.model.opens_password import opens_password
from dan.model.path_start import path_start
from dan.model.query_marks import QUERY_MARKS
from dan.model.remote_start import remote_start
from dan.model.url_starts import url_starts
from dan.model.without_credentials import without_credentials
from dan.model.without_query import without_query
from dan.model.word_delimiters import WORD_DELIMITERS
from dan.model.word_end import word_end

_TRAILING = ".,);"


def _end_past_at(text: str, at: int, end: int) -> int:
    return end if at < 0 else word_end(text, at + 1, len(text))


def _password_url_end(text: str, starts: list[int], index: int, head: str, head_end: int) -> int:
    end = word_end(text, head_end, len(text))
    if "@" in text[head_end:end]:
        return end
    port = head.partition(":")[2].rstrip(_TRAILING)
    if port and not (port.isascii() and port.isdigit()):
        return _end_past_at(text, text.find("@", end), end)
    return _end_past_at(text, text.find("@", end, next_start(text, starts, index + 1, end)), end)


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
        end = word_end(text, position, len(text))
        word = text[position:end]
        body = word.rstrip(_TRAILING)
        start = path_start(body)
        shown = word if start < 0 else body[:start] + without_query(body[start:]) + word[len(body):]
        scrubbed += [shown, text[end:end + 1]]
        position = end + 1
    return "".join(scrubbed)


def _quotes_remote(text: str, quote: int, at: int) -> bool:
    closing = ">" if text[quote] == "<" else text[quote]
    end = word_end(text, at + 1, len(text))
    return word_end(text, quote + 1, at) == at and text[end:end + 1] == closing


def _piece_start(text: str, floor: int, at: int) -> int:
    position = floor
    while (end := word_end(text, position, at)) < at:
        opens_quote = text[end] in WORD_DELIMITERS and not _quotes_remote(text, end, at)
        word = text[position:end + opens_quote]
        if opens_password(word, len(word)):
            return position
        position = end + 1
    return position


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while (at := text.find("@", position)) >= 0:
        start = _piece_start(text, position, at)
        end = word_end(text, at + 1, len(text))
        scrubbed += [_scrubbed_paths(text[position:start]), _scrubbed_piece(text[start:end])]
        position = end
    return "".join(scrubbed) + _scrubbed_paths(text[position:])


def _url_end(text: str, starts: list[int], index: int) -> int:
    rest = text.index("://", starts[index]) + 3
    head_end = word_end(text, rest, len(text), "/")
    head = text[rest:head_end]
    if ":" in head and "@" not in head:
        return _password_url_end(text, starts, index, head, head_end)
    limit = next_start(text, starts, index + 1, head_end)
    query = word_end(text, head_end if "@" in head else rest, limit, QUERY_MARKS)
    end = word_end(text, query, len(text)) if text[query:query + 1] in tuple(QUERY_MARKS) else query
    if "@" in text[head_end:end]:
        return end
    if "@" in head and not opens_password(text[head_end + 1:end], query - head_end - 1):
        return end
    return _end_past_at(text, text.find("@", end, limit), end)


def text_without_credentials(text: str) -> str:
    starts = url_starts(text)
    scrubbed = []
    position = 0
    for index, start in enumerate(starts):
        if start >= position:
            end = _url_end(text, starts, index)
            scrubbed += [_scrubbed_words(text[position:start]), _scrubbed_url(text[start:end])]
            position = end
    return "".join(scrubbed) + _scrubbed_words(text[position:])
