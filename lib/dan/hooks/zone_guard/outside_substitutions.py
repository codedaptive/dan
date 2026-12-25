from dan.hooks.zone_guard.substitution_spans import substitution_spans


def outside_substitutions(text: str) -> str:
    """The shell text `text` with each outermost command substitution made the literal word SUBSTITUTION: the
    commands a runner's shell runs from it, without those inside its `$( )` and backticks."""
    return substitution_spans(text)[0].replace("$SUBSTITUTION", "SUBSTITUTION")
