# The shell keywords that may lead a part's words before its command: segments splits at `;` and newlines, so the
# body of an `if`, `while`, `until` or `for` starts with one of them, and a part's plain words keep them (strip_prefix drops only a leading `!`).
_KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "{", "!"}


def command_start(words: list[str]) -> int:
    """The index in `words` of the command word, after any leading shell keywords (_KEYWORDS); len(words) when there
    is none."""
    return next((i for i, word in enumerate(words) if word not in _KEYWORDS), len(words))
