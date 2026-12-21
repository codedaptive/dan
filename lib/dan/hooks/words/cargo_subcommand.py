_VALUED = {"-C", "--config", "-Z", "--color", "--manifest-path", "--target-dir"}


def cargo_subcommand(args: list[str]) -> str:
    remaining = iter(args)
    for word in remaining:
        if word in _VALUED:
            next(remaining, None)
        elif not word.startswith(("-", "+")):
            return word
    return ""
