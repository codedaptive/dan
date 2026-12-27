from dan.hooks.zone_guard.runner_spans import runner_spans


def kept_spans(line: str, word: str) -> list[tuple[int, int, bool]]:
    """The start and end of each outermost substitution of the runner's argument `word`, and whether its commands may
    run with the exports `word` makes: False only for one the top-level command `line` holds as written and the shell
    reading `line`, or one running a substitution of it, runs itself."""
    return [(start, end, escaped or left or word[start:end] not in line)
            for start, end, escaped, left in runner_spans(line, word, nested=False)]
