from dan.hooks.zone_guard.outside_substitutions import outside_substitutions
from dan.hooks.zone_guard.runner_spans import runner_spans


def runner_text(line: str, word: str) -> str:
    """The runner's argument `word` as the runner's shell parses it: outside_substitutions' reading, but with each
    substitution kept that the shell reading the top-level command `line` leaves as text (runner_spans)."""
    out, start = [], 0
    for begin, end, _, left in runner_spans(line, word):
        if left:
            out += outside_substitutions(word[start:begin]), word[begin:end]
            start = end
    return "".join([*out, outside_substitutions(word[start:])])
