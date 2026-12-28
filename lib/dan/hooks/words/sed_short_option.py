_FLAGS = {"sed": "bnErsuzal", "gsed": "bnErsuz"}


def sed_short_option(cmd: str, word: str, following: str | None) -> tuple[str, str, bool] | None:
    for index, key in enumerate(word[1:], 2):
        if key in "iI":
            rest = word[index:]
            return key, rest, not rest and following == ""
        if key in "efl":
            rest = word[index:]
            value = rest or following or ""
            if key != "l" or cmd == "gsed" or value.isdigit():
                return key, value, not rest
        if key not in _FLAGS[cmd]:
            return "unknown", word, False
    return None
