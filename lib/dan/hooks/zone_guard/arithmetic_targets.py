import re

_PUNCTUATION = ";&|<>()"
_TARGET = r"(\$\{[^}]*\}|\$\w+|`[^`]*`|(?<![\w$])[A-Za-z_]\w*(?:\[[^\]]*\])?)"
_SET = re.compile(_TARGET + r"\s*(?:=(?!=)|(?:\*\*|[-+*/%^])=|(?:<<|>>|&&|\|\||[&|])\s*=|\+\+|--)")
_STEPPED = re.compile(r"(?:\+\+|--)\s*" + _TARGET)
_BARE = re.compile(r"\(\s*([A-Za-z_]\w*)\s*\)(?:\s*(?=\[))?")
_OLD = re.compile(r"\$\[((?:[^\[\]]|\[[^\]]*\])*)\]")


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
    return texts + _OLD.findall(word)


def _texts(toks: list[str]) -> list[str]:
    texts, i = [], 0
    while i < len(toks):
        end = _close(toks, i + 1) if toks[i] == "((" else None
        if end is not None:
            texts.append(_joined(toks[i + 1:end]))
            i = end + 2
            continue
        j = i + 1
        while "$[" in toks[i] and j < len(toks) and _opened(" ".join(toks[i:j])):
            j += 1
        texts += _word_texts(_joined(toks[i:j]))
        i += 1
    return texts


def _joined(items: list[str]) -> str:
    return " ".join(item for item in items if item != ";")


def _opened(text: str) -> bool:
    return text.count("[") > text.count("]")


def _unwrap(text: str) -> str:
    while (bare := _BARE.sub(r"\1", text)) != text:
        text = bare
    return text


def arithmetic_targets(toks: list[str]) -> list[str]:
    return [found.group(1) for text in _texts(toks) for pattern in (_SET, _STEPPED)
            for found in pattern.finditer(_unwrap(text))]
