import re

from dan.model.opens_password import opens_password
from dan.model.trailing_marks import TRAILING_MARKS
from dan.model.url_starts import url_starts
from dan.model.user_colon import user_colon

_WORD_BEFORE_URL = re.compile(r"""(?<!\S)(\S++) ?(?=\s*["'(<\[{]*[A-Za-z][A-Za-z0-9+.\-]*://)""")
_FIRST_SEGMENT = re.compile(r"[^\s/?#]*/(?:/|\.{1,2}/|~/)*([^\s/?#]*)\S*")


def _word_opens(word: str, last_at: int) -> bool:
    colon = user_colon(word, len(word))
    if colon < 0 or colon < last_at or "://" in word or "." in word[:colon] or "/" in word[:colon]:
        return False
    run = word[colon + 1:].rstrip(TRAILING_MARKS)
    return run != "" and not run.isdigit()


def _segment_opens(segment: str) -> bool:
    run = segment[user_colon(segment, len(segment)) + 1:].rstrip(TRAILING_MARKS)
    return opens_password(segment, len(segment)) and not run.isdigit()


def _without_open_words(text: str) -> str:
    last_at = text.rfind("@")
    return _WORD_BEFORE_URL.sub(
        lambda match: "" if _word_opens(match[1], last_at - match.start()) else match[0], text)


def _without_open_segments(text: str) -> str:
    last_at = text.rfind("@")
    kept = []
    position = 0
    for start in url_starts(text):
        segment = _FIRST_SEGMENT.match(text, text.index("://", start) + 3)
        colon = segment and segment.start(1) + user_colon(segment[1], len(segment[1]))
        if start >= position and segment and colon > last_at and _segment_opens(segment[1]):
            kept.append(text[position:segment.start(1)])
            position = segment.end()
    return "".join(kept) + text[position:]


def drop_free_openers(text: str) -> str:
    return _without_open_segments(_without_open_words(text))
