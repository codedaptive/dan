def _long(word, words, runs, valued, attached):
    """The value of the long option `word` when it names one of the `runs` long names: its `=value`, else the next
    word taken from `words` (none when `attached`: an optional value is attached only). Else None, skipping the next
    word for a name in `valued`. Any prefix of a run name counts: git takes a unique prefix as the option and refuses
    an ambiguous one, so the line is judged either way."""
    name, eq, value = word.partition("=")
    if any(run.startswith(name) for run in runs):
        return value if eq or attached else next(words, "")
    if not eq and name in valued:
        next(words, None)
    return None


def _short(word, words, runs, valued, attached):
    """The value of the run letter (`runs`) in the short option bundle `word`: the rest of the bundle, else the next
    word from `words` (none when the run letter is in `attached`); else None. A letter in `valued` takes the rest or
    the next word as its own value, and one in `attached` (an optional value) the rest only, which ends the bundle."""
    for k, letter in enumerate(word[1:], 2):
        if letter in runs:
            return word[k:] or ("" if letter in attached else next(words, ""))
        if letter in valued:
            if not word[k:]:
                next(words, None)
            return None
        if letter in attached:
            return None
    return None


def run_option_values(rest, table):
    """The values of the options among the words `rest` that name a command line git runs, read as git's option
    parser reads them up to `--`. `table` is (the run short letters, the run long names with their `--`, the short
    letters that take a value, the short letters whose optional value is attached only (a run letter among them takes
    no next word, nor do its long names), the other long names that take the next word as their value). The tables
    need not list every option: a missing valued option only leaves its value to be read as a word, which judges
    more, never less."""
    runs_short, runs_long, valued_short, attached_short, valued_long = table
    found, words = [], iter(rest)
    for word in words:
        if word == "--":
            break
        if word.startswith("--"):
            value = _long(word, words, runs_long, valued_long, bool(set(runs_short) & set(attached_short)))
        elif word.startswith("-") and len(word) > 1:
            value = _short(word, words, runs_short, valued_short, attached_short)
        else:
            value = None
        if value is not None:
            found.append(value)
    return found
