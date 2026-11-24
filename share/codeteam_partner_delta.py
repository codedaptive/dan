"""partner_delta: the paths a folder sitting on a merge holds in its index from the merge's partner side, for
jj_seen_changes. Land's uncommitted check (bin/land_v55/uncommitted.py) does not call it; it has its own
_partner_delta with the same rule."""


def partner_delta(git, root, head: str, partners: list[str]) -> set[str]:
    """The paths whose index holds a partner's side of the merge, git HEAD (head) being the own side.

    Each partner is judged on its own: one that is an ancestor of head is its own merge base and adds nothing; for the
    others, each path the partner changed since its merge base with head while head did not, and whose index matches
    that partner. A path the own side changed is never the partner's, so a staged own edit still counts. git is called
    as git(*args, cwd=root) and returns its output; a failing git call raises as git raises."""
    delta = set()
    for partner in partners:
        base = git("merge-base", head, partner, cwd=root).strip()
        delta |= _names(git, root, base, partner) - _names(git, root, base, head) - _names(git, root, "--cached",
                                                                                            partner)
    return delta


def _names(git, root, *revs: str) -> set[str]:
    """The paths `git diff` lists for revs, renames as a delete and an add."""
    return set(git("diff", "--name-only", "-z", "--no-renames", *revs, cwd=root).split("\0")) - {""}
