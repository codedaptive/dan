from dan.hooks.words.long_option import long_option


def zone_ref_words(rest, short_valued="", longs="", long_valued=""):
    """The words after a git subcommand, read as its option parser reads them: a list of (option, value) pairs and
    the list of the other words (names, refspecs, paths). `longs` and `long_valued` are the command's long option
    names, space-separated, without their `--`. An option is a short letter (a bundle such as `-fq` gives one pair
    per letter) or `--` and a name from `longs`, an abbreviation resolved by long_option (an unknown or ambiguous
    one kept as written). A short letter in `short_valued` takes the rest of its bundle or else the next word as its
    value; a long name in `long_valued` takes its `=value` or else the next word. Other options have the value None,
    or their `=value`. Every word after `--` is a name."""
    longs = tuple(f"--{name}" for name in longs.split())
    long_valued = {f"--{name}" for name in long_valued.split()}
    opts, names = [], []
    words = iter(rest)
    for word in words:
        if word == "--":
            names.extend(words)
            break
        if word.startswith("--"):
            name, eq, value = word.partition("=")
            option = long_option(name, longs) or name
            if not eq:
                value = next(words, None) if option in long_valued else None
            opts.append((option, value))
        elif word.startswith("-") and len(word) > 1:
            for k, letter in enumerate(word[1:], 2):
                if letter in short_valued:
                    opts.append((letter, word[k:] or next(words, None)))
                    break
                opts.append((letter, None))
        else:
            names.append(word)
    return opts, names
