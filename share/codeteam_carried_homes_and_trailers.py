"""What commit_owners reads about open work orders' trees (Orc #6811, D559): each order's branch and tree, and each
unlanded commit's Worktree trailer."""
from collections.abc import Callable, Iterable, Mapping


def homes_and_trailers(records: Iterable[dict], landing: str,
                       read_trailers: Callable[[str | None, str], Mapping[str, str]]
                       ) -> tuple[dict[str, list[str]], dict[str, str]]:
    """({work order: its branch and tree, those the record names}, {commit: its Worktree trailer}) for these work order
    records. read_trailers(tree, landing) gives a tree's unlanded commits' trailers (commit_worktrees)."""
    records = list(records)
    homes = {rec["wo"]: [rec[key] for key in ("branch", "tree") if rec.get(key)] for rec in records}
    trailers = {commit: worktree for rec in records
                for commit, worktree in read_trailers(rec.get("tree"), landing).items()}
    return homes, trailers
