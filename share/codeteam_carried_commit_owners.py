"""Which open work order owns each unlanded commit (Orc #6811, D559): every commit goes to exactly one order, so a
landing set is judged on its members' own commits only."""
from collections.abc import Collection, Iterable, Mapping

from codeteam_carried_order import Order
from codeteam_carried_trailer_holder import trailer_holder


def _owner(holders: list[Order], homes: Mapping[str, Collection[str]], trailer: str | None) -> str:
    """The owner among the orders holding one commit: the trailer's tree; else the holder the other holders were cut
    on: no other holder holds a strict subset of its commits; else, of those, the one cut first, the name first on a
    tie."""
    named = trailer_holder(holders, homes, trailer)
    if named:
        return named.wo
    sets = {order.wo: set(order.commits) for order in holders}
    lowest = [order for order in holders
              if not any(sets[other.wo] < sets[order.wo] for other in holders)]
    return min(lowest, key=lambda order: (order.cut, order.wo)).wo


def commit_owners(orders: Iterable[Order], homes: Mapping[str, Collection[str]],
                  trailers: Mapping[str, str]) -> dict[str, str]:
    """{commit: the work order owning it} for every commit of every order. homes gives each work order's branch and
    tree, trailers each commit's Worktree trailer. The trailer is asked first because the commit graph cannot tell a
    tree fast-forwarded onto another's tip from one cut on it. The provenance hook writes the branch name at commit
    time as the trailer, the only record of which tree made a commit; a detached HEAD writes "HEAD", which names no
    tree."""
    holders: dict[str, list[Order]] = {}
    for order in orders:
        for commit in order.commits:
            holders.setdefault(commit, []).append(order)
    return {commit: _owner(held, homes, trailers.get(commit)) for commit, held in holders.items()}
