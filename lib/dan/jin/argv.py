"""Jin accepts --json before the command separator."""


def prove_words(binary):
    """The unfiltered proof used for a queued job or an integration step."""
    return [binary, "prove", "--json"]


def json_words(words):
    end = words.index("--") if "--" in words else len(words)
    return [*words[:end], "--json", *words[end:]]
