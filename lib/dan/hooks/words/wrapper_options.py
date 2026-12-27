from dan.hooks.words.long_option import long_option


def _long(word, words, i, valued, longs, named):
    name, eq, val = word.partition("=")
    option = long_option(name, longs)
    letter = longs.get(option)
    if letter is None:
        return i, None, word
    if letter in valued and not eq and i < len(words):
        val, i = words[i], i + 1
    if named is not None:
        named.append((option, val))
    return i, letter, val


def _short(word, words, i, valued, optional, known, read):
    for k, c in enumerate(word[1:], 2):
        if c in valued or c in optional:
            val = word[k:]
            if not val and c in valued and i < len(words):
                val, i = words[i], i + 1
            read.append((c, val))
            break
        if c not in known:
            read.append((None, word))
        read.append((c, ""))
    return i


def wrapper_options(words: list[str], i: int, valued: str, optional: str = "", longs: dict[str, str] | None = None,
                    flags: str = "", every: list[tuple[str | None, str]] | None = None, *,
                    named: list[tuple[str, str]] | None = None) -> tuple[int, dict[str | None, str]]:
    """(the index of the first word after the options from words[i], {letter: value}) for a wrapper whose options
    getopt reads up to its first operand, as `+` in its option string asks: a lone `-` is an operand and `--` ends
    the options. `valued` letters take an attached value or the next word, `optional` letters only an attached one
    (`-iREPL`; "" without). A cluster's letters are flags up to the first that takes a value (`-0tI{}`). A long
    option, given whole or as a unique prefix (long_option), is stored under the letter `longs` maps it to, taking
    `=value`, or the next word when that letter is in `valued`. The table names a short letter when it is in
    `valued`, `optional` or `flags` or is one `longs` maps to; an option it does not name is stored under None (the
    word as given), read as a flag, so a runner can tell its parse met an option it cannot read (runner_command).
    {letter: value} keeps a repeated option's last value; a list given as `every` gets each (key, value) read, in
    order. `named` gets each recognized (full long name, value) in order."""
    longs, read = longs or {}, []
    known = valued + optional + flags + "".join(filter(None, longs.values()))
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        word, i = words[i], i + 1
        if word == "--":
            break
        if word.startswith("--"):
            i, letter, val = _long(word, words, i, valued, longs, named)
            read.append((letter, val))
        else:
            i = _short(word, words, i, valued, optional, known, read)
    if every is not None:
        every.extend(read)
    return i, dict(read)
