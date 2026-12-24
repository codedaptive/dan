from string import punctuation

PREFIX_PUNCTUATION = "".join(c for c in punctuation if c not in "/~.")


def punctuation_value(word: str) -> str | None:
    value = word.lstrip(PREFIX_PUNCTUATION)
    return value if value and value != word else None
