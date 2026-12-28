_SPECIAL_BUILTINS = frozenset(": . break continue exec exit export readonly return set shift times trap unset".split())


def special_prefix(raw: list[str], own: dict[str, str]) -> list[str]:
    names = []
    for word in raw:
        if "=" not in word:
            return names if word in _SPECIAL_BUILTINS else []
        name = word.partition("=")[0].partition("[")[0].removesuffix("+")
        if name not in own:
            return []
        names.append(name)
    return []
