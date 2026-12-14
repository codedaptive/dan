def long_option(name, names):
    """The one entry of `names` that the long option `name` (its `--` included) names, read as getopt_long reads it:
    an exact match wins (--login over --login-class), else the one entry `name` is a prefix of (--ed is --edit).
    None when no entry matches or several do: getopt_long rejects an ambiguous prefix, so the word is no option."""
    if name in names:
        return name
    hits = [n for n in names if n.startswith(name)]
    return hits[0] if len(hits) == 1 else None
