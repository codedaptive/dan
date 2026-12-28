import re


_SUBSCRIPT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\[")


def split_assignment(word: str) -> tuple[str, str, str]:
    opening = _SUBSCRIPT.match(word)
    if not opening:
        return word.partition("=")
    depth = 1
    for i in range(opening.end(), len(word)):
        depth += (word[i] == "[") - (word[i] == "]")
        if depth:
            continue
        if word.startswith(("=", "+="), i + 1):
            split = word.index("=", i + 1)
            return word[:split], "=", word[split + 1:]
        break
    return word.partition("=")
