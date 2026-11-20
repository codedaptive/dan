"""Which other open work orders a landing set carries commits of (Orc-Codegraph #4653, D559; Orc #6811): a work order
cut on, or fast-forwarded onto, another's tip holds that one's commits, and landing it alone takes them onto landing
past their own Stage 3. Each commit has one owner (commit_owners), so two work orders on the very same commits do not
carry each other: only the one not owning them carries the owner."""
from collections.abc import Collection, Iterable, Mapping
from types import MappingProxyType

from codeteam_carried_order import Order
from codeteam_carried_owners import commit_owners

_NONE = MappingProxyType({})


def carried_orders(members: Iterable[Order], others: Iterable[Order], homes: Mapping[str, Collection[str]] = _NONE,
                   trailers: Mapping[str, str] = _NONE) -> dict[str, str]:
    """{work order: the first of its commits, in its own order, that it owns and the set holds} for every work order in
    others owning at least one commit a member holds, in name order. homes and trailers are commit_owners' own."""
    members, others = list(members), list(others)
    owners = commit_owners([*members, *others], homes, trailers)
    held = {commit for member in members for commit in member.commits}
    carried = {other.wo: next((commit for commit in other.commits if commit in held and owners[commit] == other.wo),
                              None) for other in sorted(others, key=lambda o: o.wo)}
    return {wo: commit for wo, commit in carried.items() if commit}
