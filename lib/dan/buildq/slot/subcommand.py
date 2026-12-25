_CARGO_VALUED = {"-C", "--config", "-Z", "--color", "--explain"}


def subcommand(name: str, args: list[str]) -> str:
    words = iter(args)
    for word in words:
        if name == "cargo" and word in _CARGO_VALUED:
            next(words, None)
        elif not word.startswith("-") and not (name == "cargo" and word.startswith("+")):
            return word
    return ""
