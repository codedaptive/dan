"""Which of the orders holding a commit its Worktree trailer names (Orc #6811, D559)."""
from collections.abc import Collection, Mapping, Sequence

from codeteam_carried_order import Order


def trailer_holder(holders: Sequence[Order], homes: Mapping[str, Collection[str]], trailer: str | None) -> Order | None:
    """The one holder whose branch or tree (homes: work order -> its branch and tree) the trailer names, or None when
    none or several do. A tree path matches when it ends with "/" + the trailer."""
    if not trailer:
        return None
    named = [order for order in holders
             if any(home == trailer or home.endswith("/" + trailer) for home in homes.get(order.wo, ()))]
    return named[0] if len(named) == 1 else None
