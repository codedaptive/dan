import re

from dan.model.drop_free_openers import drop_free_openers
from dan.model.next_start import next_start
from dan.model.opens_password import opens_password
from dan.model.path_start import path_start
from dan.model.remote_start import remote_start
from dan.model.trailing_marks import TRAILING_MARKS
from dan.model.url_starts import url_starts
from dan.model.without_credentials import without_credentials
from dan.model.without_query import without_query
from dan.model.word_delimiters import WORD_DELIMITERS
from dan.model.word_end import word_end


def _end_past_last_at(text: str, position: int, limit: int) -> int:
    at = text.rfind("@", position, limit)
    return position if at < 0 else word_end(text, at + 1, limit)


def _scrubbed_url(url: str) -> str:
    body = url.rstrip(TRAILING_MARKS)
    return without_credentials(body) + url[len(body):]


def _scrubbed_piece(piece: str) -> str:
    body = piece.rstrip(TRAILING_MARKS)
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
        body = word.rstrip(TRAILING_MARKS)
        start = path_start(body)
        shown = word if start < 0 else body[:start] + without_query(body[start:]) + word[len(body):]
        scrubbed += [shown, text[end:end + 1]]
        position = end + 1
    return "".join(scrubbed)


def _piece_start(text: str, floor: int, limit: int) -> tuple[int, bool]:
    position = floor
    while True:
        end = word_end(text, position, limit)
        word = text[position:end + (text[end] in WORD_DELIMITERS)]
        opens = opens_password(word, len(word), "@" in text[end:limit + 1])
        if opens or end == limit:
            return position, opens
        position = end + 1


def _scrubbed_words(text: str) -> str:
    scrubbed = []
    position = 0
    while (at := text.find("@", position)) >= 0:
        start, _ = _piece_start(text, position, at)
        end = word_end(text, at + 1, len(text))
        scrubbed += [_scrubbed_paths(text[position:start]), _scrubbed_piece(text[start:end])]
        position = end
    return "".join(scrubbed) + _scrubbed_paths(text[position:])


def _url_span(text: str, start: int, limit: int) -> tuple[int, int]:
    """Where the shown part of a URL ends, and where the text after the URL resumes."""
    rest = text.index("://", start) + 3
    head_end = word_end(text, rest, limit, "/")
    end = word_end(text, head_end, limit)
    head = text[rest:head_end]
    path = re.sub(r"\s.*", "", text[head_end:limit], flags=re.DOTALL).lstrip("/") if text[head_end:end] else ""
    head_opens = "@" not in head and (":" in head or head_end == end)
    if not head_opens and not opens_password(path, len(path), "@" in text[head_end:limit]):
        return end, end
    if "@" in text[head_end:limit]:
        end = _end_past_last_at(text, head_end, limit)
        return end, end
    if "@" not in text[limit:]:
        return end, end
    return rest if head_opens else head_end + 1, end + len(text[end:limit].rstrip())


def _open_piece(text: str, position: int, start: int, limit: int) -> tuple[int, int]:
    at = text.rfind("@", position, start)
    piece, opens = _piece_start(text, position if at < 0 else word_end(text, at + 1, start), start)
    end = _end_past_last_at(text, start, limit) if opens else start
    if end > start or (opens and "@" in text[limit:]):
        return piece, end
    return start, start


def text_without_credentials(text: str) -> str:
    text = drop_free_openers(text)
    starts = url_starts(text)
    scrubbed = []
    position = 0
    for index, start in enumerate(starts):
        if start < position:
            continue
        limit = next_start(text, starts, index + 1, start + 1)
        piece, end = _open_piece(text, position, start, limit)
        if end > start:
            scrubbed += [_scrubbed_words(text[position:piece]), _scrubbed_piece(text[piece:end])]
            position = end
        else:
            shown_end, resume = _url_span(text, start, limit)
            scrubbed += [_scrubbed_words(text[position:piece]), _scrubbed_url(text[start:shown_end])]
            position = resume
    return "".join(scrubbed) + _scrubbed_words(text[position:])
