from dan.hooks.words.shell_reader import ShellReader
from dan.hooks.zone_guard.segment_targets import PARAMETER


def _body_targets(text):
    start = 0
    while match := ShellReader.HEREDOC.search(text, start):
        newline = text.index("\n", match.start())
        if match["quote"] or text[match.start("word") - 1] == "\\":
            yield []
        else:
            yield PARAMETER.findall(text, newline + 1, text.rindex("\n", newline, match.end()))
        start = match.end()
        if "<<" in text[match.end("word"):newline]:
            text = text[match.end("word"):newline] + text[start:]
            start = 0


def heredoc_targets(
    text: str, parts: list[tuple[str, ...]], targets: dict[tuple[str, ...], list[str]],
) -> None:
    openers = [part for part in parts for token in part if token in ("<<", "<<-")]
    if not openers:
        return
    bodies = list(_body_targets(text))
    if len(openers) != len(bodies):
        openers = list(dict.fromkeys(openers))
        bodies = [[name for body in bodies for name in body]] * len(openers)
    for part, names in zip(openers, bodies):
        if names:
            targets.setdefault(part, []).extend(names)
