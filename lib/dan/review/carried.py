"""Review carried."""
from collections.abc import Iterable, Mapping, Sequence
from dan.model.records import Order


def _takes(member: Order, other: Order) -> bool:
    """Whether member holds commits that are other's. It does when it holds all of other's, so two work orders on the
    very same commits carry each other and land together; not when other holds all of its own and more (other was cut
    on it); and when the two have grown apart past what they share, the shared commits are the work order's cut first,
    the name first on a tie (host moved on after seed-schemaless-comment took its tip)."""
    mine, theirs = set(member.commits), set(other.commits)
    if not mine & theirs:
        return False
    if theirs <= mine:
        return True
    return not mine <= theirs and (other.cut, other.wo) < (member.cut, member.wo)


def carried_orders(members: Iterable[Order], others: Iterable[Order]) -> dict[str, str]:
    """{work order: the first of its commits, in its own order, that the set also holds} for every work order in others
    whose commits a member of the set takes, in name order."""
    members = list(members)
    held = {commit for member in members for commit in member.commits}
    return {other.wo: next(commit for commit in other.commits if commit in held)
            for other in sorted(others, key=lambda o: o.wo) if any(_takes(member, other) for member in members)}


def carried_refusal(names: Sequence[str], carried: Mapping[str, str], queued: Sequence[str]) -> str:
    """names: the set's work orders; carried: {work order: its first commit the set holds}; queued: those of carried
    already in the landing queue, which the set waits for instead of taking along."""
    joinable = [wo for wo in carried if wo not in queued]
    what = ", ".join(f"{wo} ({commit[:10]})" for wo, commit in carried.items())
    how = [f"land them together: land {names[0]} {' '.join(f'--with {wo}' for wo in [*names[1:], *joinable])}"
           ] if joinable else []
    how += [f"{wo} is already queued: run land again once it lands" for wo in queued]
    return (f"{', '.join(names)} carries unlanded commits of open work order {what}; another work order's commits "
            f"land only with it. " + "; ".join(how) + ".")
