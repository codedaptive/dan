"""covered_tree: whether a work order's tree holds nothing its zone lacks."""
from pathlib import Path

from dan.model.errors import GitError
from dan.policy.own_since import own_since
from dan.team.entries import directory


def covered_tree(ports, rec, ledgered) -> bool:
    """True when no ledger row names the tree (ledgered, from ledgered_trees), it is clean, untracked files included,
    and every commit in it has its patch in the ref own_since gives. False when ledgered is None, the record
    has no tree or zone, or a read fails."""
    if ledgered is None or not all(isinstance(rec.get(k), str) and rec.get(k) for k in ("tree", "zone")):
        return False
    tree, since = Path(rec["tree"]), own_since(rec, rec["zone"])
    if not since or tree in ledgered:
        return False
    try:
        return (directory(ports.files, tree) and not ports.git.status(str(tree))
                and not ports.git.unmatched_commits(str(tree), since, "HEAD"))
    except (GitError, ValueError, OSError):
        return False
