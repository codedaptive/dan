"""Jin accepts --json before the command separator."""


def json_words(words):
    end = words.index("--") if "--" in words else len(words)
    return [*words[:end], "--json", *words[end:]]
