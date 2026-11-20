"""Which open work order owns each unlanded commit (Orc #6811, D559): every commit goes to exactly one order, so a
landing set is judged on its members' own commits only."""
from collections.abc import Collection, Iterable, Mapping
from types import MappingProxyType

from codeteam_carried_order import Order

_NONE = MappingProxyType({})


def _trailer_holder(holders: list[Order], homes: Mapping[str, Collection[str]], trailer: str | None) -> Order | None:
    """The one holder whose branch or tree the commit's Worktree trailer names, or None when none or several do. A
    tree path matches when it ends with "/" + the trailer."""
    if not trailer:
        return None
    named = [order for order in holders
             if any(home == trailer or home.endswith("/" + trailer) for home in homes.get(order.wo, ()))]
    return named[0] if len(named) == 1 else None


def _owner(holders: list[Order], homes: Mapping[str, Collection[str]], trailer: str | None) -> str:
    """The owner among the orders holding one commit: the trailer's tree; else the holder no other holder was cut
    under (none holds a strict subset of its commits); else, of those, the one cut first, the name first on a tie."""
    named = _trailer_holder(holders, homes, trailer)
    if named:
        return named.wo
    sets = {order.wo: set(order.commits) for order in holders}
    lowest = [order for order in holders
              if not any(sets[other.wo] < sets[order.wo] for other in holders)]
    return min(lowest, key=lambda order: (order.cut, order.wo)).wo


def commit_owners(orders: Iterable[Order], homes: Mapping[str, Collection[str]] = _NONE,
                  trailers: Mapping[str, str] = _NONE) -> dict[str, str]:
    """{commit: the work order owning it} for every commit of every order. homes gives each work order's branch and
    tree, trailers each commit's Worktree trailer. The trailer is asked first because the commit graph cannot tell a
    tree fast-forwarded onto another's tip from one cut on it; only the trailer, written by the provenance hook as the
    branch name, records which tree made a commit."""
    holders: dict[str, list[Order]] = {}
    for order in orders:
        for commit in order.commits:
            holders.setdefault(commit, []).append(order)
    return {commit: _owner(held, homes, trailers.get(commit)) for commit, held in holders.items()}
