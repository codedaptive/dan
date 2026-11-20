"""An open work order's unlanded commits that another open work order owns (Orc #6811, D559): what a tree holds
only because it was cut on, or fast-forwarded onto, another order's tip."""
from collections.abc import Callable, Iterable

from codeteam_carried_order import Order
from codeteam_carried_owners import commit_owners
from codeteam_carried_worktrees import commit_worktrees


def foreign_commits(team, rec: dict, open_records: Callable[[object], Iterable[tuple[object, dict]]]) -> list[str]:
    """rec's unlanded commits, newest first, that commit_owners gives to an open work order other than rec's. team is
    the land tool's Team (its `landing` branch is read); open_records(team) gives the (record file, record) pairs, and
    the rec passed in stands for its own work order in place of the one on disk. No git call when no other order is
    open."""
    others = [other for _, other in open_records(team) if other.get("wo") != rec["wo"]]
    if not others:
        return []
    records = [rec, *others]
    homes = {r["wo"]: [r[key] for key in ("branch", "tree") if r.get(key)] for r in records}
    trailers = {commit: home for r in records for commit, home in commit_worktrees(r.get("tree"), team.landing).items()}
    own = Order.of(rec, team.landing)
    owners = commit_owners([own, *(Order.of(other, team.landing) for other in others)], homes, trailers)
    return [commit for commit in own.commits if owners[commit] != rec["wo"]]
