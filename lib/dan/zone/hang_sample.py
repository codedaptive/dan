from collections.abc import Callable

from dan.zone.load_span import LoadSpan


def hang_sample(load: LoadSpan, tree: Callable[[], dict[int, float] | None]) -> dict[int, float] | None:
    load.sample()
    return tree()
