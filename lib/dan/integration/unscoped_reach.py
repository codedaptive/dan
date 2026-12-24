from collections.abc import Callable

from dan.integration.reach_answer import reach_answer


def unscoped_reach(tree, path: str, base: str | None, docs: tuple[str, ...],
                   owners: Callable[[str], set[str]], *, ports) -> set[str] | None:
    return reach_answer(tree, path, base, docs, owners, ports=ports)[0]
