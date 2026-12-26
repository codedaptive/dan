from dan.model.scheme_characters import SCHEME_CHARACTERS
from dan.model.word_end import word_end


def _scheme_start(text: str, separator: int) -> int:
    start = -1
    for position in range(separator - 1, max(separator - 33, -1), -1):
        if text[position] not in SCHEME_CHARACTERS:
            break
        if text[position].isalnum():
            start = position
    return start


def _follows_userinfo_mark(text: str, separator: int) -> bool:
    run = separator
    while run > 0 and text[run - 1] in SCHEME_CHARACTERS:
        run -= 1
    return text[run - 1:run] in ("_", "/", ":")


def url_starts(text: str) -> list[int]:
    starts = []
    separator = text.find("://")
    while separator >= 0:
        start = _scheme_start(text, separator)
        following = separator + 3
        if start >= 0:
            end = word_end(text, separator, len(text)) if _follows_userinfo_mark(text, separator) else separator
            if "@" in text[separator:end]:
                following = end
            else:
                starts.append(start)
        separator = text.find("://", following)
    return starts
