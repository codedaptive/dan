def allexport(words: list[str], enabled: bool) -> bool:
    if words[:1] != ["set"]:
        return enabled
    options = iter(words[1:])
    for option in options:
        if option in ("-", "--") or not option.startswith(("-", "+")):
            break
        if (option.endswith("o") and next(options, None) == "allexport") or "a" in option:
            enabled = option.startswith("-")
    return enabled
