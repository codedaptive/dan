"""Which other open work orders a landing set carries commits of (Orc-Codegraph #4653, D559; Orc #6811): a work order
cut on, or fast-forwarded onto, another's tip holds that one's commits, and landing it alone takes them onto landing
past their own Stage 3. Each commit has one owner (commit_owners), and a set carries the owner of a commit it holds.
Two work orders on the very same commits carry each other unless a Worktree trailer names one of them: nothing else
tells which of them made the commits."""
from collections.abc import Collection, Iterable, Mapping

from codeteam_carried_commit_owners import commit_owners
from codeteam_carried_order import Order
from codeteam_carried_trailer_holder import trailer_holder


def _unsettled_twin(member: Order, other: Order, homes: Mapping[str, Collection[str]],
                    trailers: Mapping[str, str]) -> bool:
    """Whether other holds the very same commits as member and no commit of theirs has a trailer naming exactly one
    of the two."""
    pair = [member, other]
    return bool(other.commits) and set(member.commits) == set(other.commits) and not any(
        trailer_holder(pair, homes, trailers.get(commit)) for commit in other.commits)


def carried_orders(members: Iterable[Order], others: Iterable[Order], homes: Mapping[str, Collection[str]],
                   trailers: Mapping[str, str]) -> dict[str, str]:
    """{work order: a commit of it the set holds} for every work order in others that is a member's unsettled twin
    (the first of its commits) or owns a commit a member holds (the first such, in its own order), in name order.
    homes and trailers are commit_owners' own."""
    members, others = list(members), list(others)
    owners = commit_owners([*members, *others], homes, trailers)
    held = {commit for member in members for commit in member.commits}
    carried = {}
    for other in sorted(others, key=lambda o: o.wo):
        if any(_unsettled_twin(member, other, homes, trailers) for member in members):
            carried[other.wo] = other.commits[0]
        elif owned := next((commit for commit in other.commits if commit in held and owners[commit] == other.wo),
                           None):
            carried[other.wo] = owned
    return carried
