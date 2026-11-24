# own_commits: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its private helper comes first: own_commits is its only caller.

def _first_parent_commits(team: Team, tip: str) -> set[str]:
    return set(out(team.repo, "rev-list", "--first-parent", tip, "--not", *landed_refs(team, team.repo)).splitlines())


def own_commits(team: Team, tip: str, partner_tips: list[str], seen: list[str]) -> list[str]:
    """A work order's own unseen commits at tip. Alone, its review_range. In a landing set, a commit on some
    partner's own first-parent chain and not on tip's is the partner's and drops out; every other commit stays,
    plus each merge commit that carries edits of its own (a file that differs from every parent), so an edit made
    while merging a partner is still the work order's. The chain rule never drops a merge both chains share (a
    partner fast-forwarded onto it); like every merge, it counts only when it carries edits of its own. A
    fast-forward onto a partner's tip puts the partner's chain on tip's own, so git cannot tell the two apart and
    those commits stay the work order's: a --no-ff merge is the remedy."""
    if not partner_tips:
        return review_range(team, tip, seen)
    theirs = set().union(*(_first_parent_commits(team, partner) for partner in partner_tips)) \
        - _first_parent_commits(team, tip)
    merges = out(team.repo, "rev-list", "--merges", tip, "--not", *landed_refs(team, team.repo), *seen).splitlines()
    return [commit for commit in review_range(team, tip, seen) if commit not in theirs] + \
        [merge for merge in merges if merge not in theirs and
         out(team.repo, "diff-tree", "-c", "--no-commit-id", "--name-only", "-r", merge)]
