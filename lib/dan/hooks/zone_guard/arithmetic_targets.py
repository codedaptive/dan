import re

_PUNCTUATION = ";&|<>()"
_TARGET = r"(\$\{[^}]*\}|\$\w+|`[^`]*`|(?<![\w$])[A-Za-z_]\w*(?:\[[^\]]*\])?)"
_SET = re.compile(_TARGET + r"\s*(?:=(?!=)|(?:\*\*|[-+*/%^])=|(?:<<|>>|[&|])\s*=|\+\+|--)")
_STEPPED = re.compile(r"(?:\+\+|--)\s*" + _TARGET)


def _close(items: list[str], start: int) -> int | None:
    depth = 2
    for j in range(start, len(items)):
        item = items[j]
        if item.strip(_PUNCTUATION):
            continue
        if item == ")" and depth == 2 and items[j + 1:j + 2] != [")"]:
            return None
        depth += item.count("(") - item.count(")")
        if depth <= 0:
            return j - 1
    return len(items)


def _word_texts(word: str) -> list[str]:
    texts = []
    at = word.find("$((")
    while at >= 0:
        end = _close(list(word), at + 3)
        if end is not None:
            texts.append(word[at + 3:end])
        at = word.find("$((", at + 3)
    return texts


def _texts(toks: list[str]) -> list[str]:
    texts, i = [], 0
    while i < len(toks):
        end = _close(toks, i + 1) if toks[i] == "((" else None
        if end is None:
            texts += _word_texts(toks[i])
            i += 1
        else:
            texts.append(" ".join(toks[i + 1:end]))
            i = end + 2
    return texts


def arithmetic_targets(toks: list[str]) -> list[str]:
    return [found.group(1) for text in _texts(toks) for pattern in (_SET, _STEPPED)
            for found in pattern.finditer(text)]
