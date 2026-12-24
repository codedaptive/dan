"""Recover the caller's text without the generated request list and trailers."""
import re

from dan.model.errors import JjError

_WUJI_TRAILER = re.compile(r"Wuji-[\w-]+: ")
_REQUEST = re.compile(r"- \S+: \S.*")
_TRAILER = re.compile(r"[\w-]+: ")


def _split_squash(squash_message: str) -> tuple[str, list[str], list[str]]:
    text = squash_message.strip()
    paragraphs = text.split("\n\n")
    tail = paragraphs.pop().splitlines()
    wuji = [index for index, line in enumerate(tail) if _WUJI_TRAILER.match(line)]
    if not wuji or not all(_TRAILER.match(line) for line in tail[wuji[-1]:]):
        return text, [], []
    del tail[wuji[-1] + 1:]
    while tail and _WUJI_TRAILER.match(tail[-1]):
        tail.pop()
    head = paragraphs[-1].splitlines() if paragraphs else []
    if head and all(line.startswith("- ") for line in head):
        paragraphs.pop()
    else:
        head = []
    marked = head + [line for line in tail if line.startswith("- ")]
    lines = [line for line in marked if _REQUEST.fullmatch(line)]
    malformed = [line for line in marked if not _REQUEST.fullmatch(line)]
    for block in (head, tail):
        kept = [line for line in block if not _REQUEST.fullmatch(line)]
        if kept:
            paragraphs.append("\n".join(kept))
    return "\n\n".join(paragraphs), lines, malformed


def caller_text(squash_message):
    return _split_squash(squash_message)[0]


def request_lines(squash_message):
    _, lines, malformed = _split_squash(squash_message)
    if malformed:
        raise JjError(f"malformed request lines: {'; '.join(malformed)}")
    return lines


def default_message(name, current):
    text = caller_text(current)
    if text and not re.fullmatch(rf"{re.escape(name)}: \d+ requests", text):
        return text
    return None
