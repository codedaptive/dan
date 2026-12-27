import re

from dan.model.next_start import next_start
from dan.model.trailing_marks import TRAILING_MARKS
from dan.model.url_starts import url_starts
from dan.model.user_colon import user_colon

_OPEN_CHARS = "\"'`(<[{"
_OPEN_MARKS = re.escape(_OPEN_CHARS)
_WORD_BEFORE_URL = re.compile(
    rf"(?<!\S)(\S*[^\s{_OPEN_MARKS}](?:[{_OPEN_MARKS}]+(?= ))?) ?(?=\s*[{_OPEN_MARKS}]*(?<![A-Za-z0-9+.\-])[A-Za-z][A-Za-z0-9+.\-]*://)")
_FIRST_SEGMENT = re.compile(r"[^\s/?#]*/(?:/|\.{1,2}/|~/)*([^\s/?#]*)\S*")


def _is_number_run(run: str) -> bool:
    return run.rstrip(TRAILING_MARKS).strip("0123456789:") == ""


def _is_bare_name(user: str) -> bool:
    return not any(mark in user for mark in "./@")


def _word_opens(word: str, last_at: int) -> bool:
    colon = user_colon(word, len(word))
    if colon < 0 or colon < last_at or word.startswith("://", colon):
        return False
    user, run = word[:colon], word[colon + 1:].rstrip(TRAILING_MARKS + _OPEN_CHARS)
    if _is_number_run(run):
        return False
    if "@" in user:
        return not any(mark in run for mark in "/.")
    return _is_bare_name(user)


def _segment_user_opens(user: str) -> bool:
    before_at, at, name = user.rpartition("@")
    if at:
        return not any(mark in before_at for mark in ",;|")
    return _is_bare_name(name)


def _without_open_words(text: str) -> str:
    last_at = text.rfind("@")
    return _WORD_BEFORE_URL.sub(
        lambda match: "" if _word_opens(match[1], last_at - match.start()) else match[0], text)


def _open_span(text: str, starts: list[int], index: int) -> tuple[int, int] | None:
    segment = _FIRST_SEGMENT.match(text, text.index("://", starts[index]) + 3)
    if not segment:
        return None
    colon = user_colon(segment[1], len(segment[1]))
    if colon < 0 or not _segment_user_opens(segment[1][:colon]):
        return None
    begin = segment.start(1)
    limit = next_start(text, starts, index + 1, begin)
    password_start = begin + colon + 1
    password = text[password_start:min(segment.end(), limit)]
    if "@" in text[password_start:limit] or _is_number_run(password):
        return None
    return begin, password_start + len(password.rstrip(TRAILING_MARKS))


def _without_open_segments(text: str) -> str:
    starts = url_starts(text)
    kept = []
    position = 0
    for index, start in enumerate(starts):
        span = _open_span(text, starts, index) if start >= position else None
        if span:
            kept.append(text[position:span[0]])
            position = span[1]
    return "".join(kept) + text[position:]


def drop_free_openers(text: str) -> str:
    return _without_open_segments(_without_open_words(text))
