from zone_guard.long_option import long_option


def wrapper_options(words, i, valued, optional="", longs=None):
    """(the index of the first word after the options from words[i], {letter: value}) for a wrapper whose options
    getopt reads up to its first operand, as `+` in its option string asks: a lone `-` is an operand and `--` ends
    the options. `valued` letters take an attached value or the next word, `optional` letters only an attached one
    (`-iREPL`; "" without). A cluster's letters are flags up to the first that takes a value (`-0tI{}`). A long
    option, given whole or as a unique prefix (long_option), is stored under the letter `longs` maps it to (None
    for one it does not name), taking `=value`, or the next word when that letter is in `valued`."""
    longs, opts = longs or {}, {}
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        word, i = words[i], i + 1
        if word == "--":
            break
        if word.startswith("--"):
            name, eq, val = word.partition("=")
            letter = longs.get(long_option(name, longs))
            if letter is not None and letter in valued and not eq and i < len(words):
                val, i = words[i], i + 1
            opts[letter] = val
            continue
        for k, c in enumerate(word[1:], 2):
            if c in valued or c in optional:
                val = word[k:]
                if not val and c in valued and i < len(words):
                    val, i = words[i], i + 1
                opts[c] = val
                break
            opts[c] = ""
    return i, opts
