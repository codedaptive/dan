from dan.hooks.zone_guard.ccwuji_words import ccwuji_words


def ccwuji_help(args: list[str]) -> bool:
    """Whether the `ccwuji` command's words `args` ask for help or the version. `--help` or `-h` asks for help before
    any `--` word, even right after --key or --actor, which never take it as their value; `--version` asks for the
    version only when it is the one word left once the known global options and their values (ccwuji_words) are taken
    out."""
    words = ccwuji_words(args)
    plain = []
    while words and words[0] != "--":
        if words[0] in ("--help", "-h"):
            return True
        plain.append(words[0])
        words = ccwuji_words(words[1:])
    return plain == ["--version"] and not words
