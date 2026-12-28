from dan.hooks.words.heredoc_texts import heredoc_texts
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.segment_targets import PARAMETER


def _body_targets(text):
    try:
        bodies = heredoc_texts(text)
    except (ValueError, RecursionError):
        yield ["?"]
        return
    for body in bodies:
        yield [] if body is None else PARAMETER.findall(body) + arithmetic_targets([body])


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
