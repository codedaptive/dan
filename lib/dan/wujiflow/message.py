"""Recover the caller's text without the generated request list and trailers."""
import re

_WUJI_TRAILER = re.compile(r"Wuji-[\w-]+: ")


def caller_text(squash_message):
    # ccwuji's squash message is the caller's text (or, with none, ccwuji's default subject "<zone>: <n> requests"),
    # then a paragraph of "- <request>: <subject>" lines, then a paragraph of Wuji-<Key> trailers (`ccwuji help
    # squash`). Only a last paragraph made wholly of those trailers is ccwuji's, so a caller's own last paragraph (a
    # Doc-Level line, or the whole text when there is one paragraph) is kept. A message of trailers alone gives an
    # empty text; a default subject comes back as it is, and rework leaves it out.
    paragraphs = squash_message.strip().split("\n\n")
    if all(_WUJI_TRAILER.match(line) for line in paragraphs[-1].splitlines()):
        paragraphs.pop()
        if paragraphs and all(line.startswith("- ") and ": " in line for line in paragraphs[-1].splitlines()):
            paragraphs.pop()
    return "\n\n".join(paragraphs)


def default_message(name, current):
    text = caller_text(current)
    if text and not re.fullmatch(rf"{re.escape(name)}: \d+ requests", text):
        return text
    return None
