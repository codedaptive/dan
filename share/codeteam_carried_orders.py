"""Which other open work orders a landing set carries commits of (Orc-Codegraph #4653, D559): a work order cut on
another's tip holds that one's commits, and landing it alone takes them onto landing past their own Stage 3."""
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import NamedTuple


class Order(NamedTuple):
    """A work order's commits not on landing, newest first, and when it was cut."""
    commits: Sequence[str]
    cut: datetime


def _takes(member: Order, other: Order) -> bool:
    """Whether member holds commits that are other's. It does when it holds all of other's; not when other holds all
    of its own (other was cut on it); and when the two have grown apart past what they share, the shared commits are
    the work order's cut first (host moved on after seed-schemaless-comment took its tip)."""
    mine, theirs = set(member.commits), set(other.commits)
    if not mine & theirs:
        return False
    if theirs <= mine:
        return True
    return not mine <= theirs and other.cut < member.cut


def carried_orders(members: Mapping[str, Order], others: Mapping[str, Order]) -> dict[str, str]:
    """{work order: the first of its commits, in its own order, that the set also holds} for every work order in others
    whose commits a member of the set takes, in name order."""
    held = {commit for member in members.values() for commit in member.commits}
    return {name: next(commit for commit in others[name].commits if commit in held)
            for name in sorted(others) if any(_takes(member, others[name]) for member in members.values())}
