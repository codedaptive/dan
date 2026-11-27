"""partner_delta: the staged paths a folder sitting on a merge holds from the merge's partner side, for
its two callers: jj_seen_changes, and land's uncommitted check (bin/land_v55/uncommitted.py, through its
_partner_delta)."""


def partner_delta(git, root, head: str, partners: list[str], merge: str, own: set[str]) -> set[str]:
    """The union over each partner of the paths it changed since its merge base with git HEAD, minus the paths whose
    index differs from @ (the folder's jj working-copy commit, read with --ignore-working-copy), and minus the paths @
    changes against its merged parents (an own edit jj has already folded into @), a rename's source and target both.
    A path only the own side changed never enters the set; a path both sides changed is dropped only when its index
    equals @ and @ does not change it.

    head is git HEAD, merge @'s commit ID and own the paths @ changes. git is called as git(*args, cwd=root) and
    returns its output; a failing git call raises as git raises."""
    delta = set()
    for partner in partners:
        delta |= _names(git, root, git("merge-base", head, partner, cwd=root).strip(), partner)
    return delta - _names(git, root, "--cached", merge) - own


def _names(git, root, *revs: str) -> set[str]:
    """The paths `git diff` lists for revs, renames as a delete and an add."""
    return set(git("diff", "--name-only", "-z", "--no-renames", *revs, cwd=root).split("\0")) - {""}
