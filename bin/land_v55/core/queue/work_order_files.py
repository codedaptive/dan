# work_order_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its private helper comes first: work_order_files is its only caller.

def _first_parent_commits(team: Team, tip: str) -> set[str]:
    return set(out(team.repo, "rev-list", "--first-parent", "--no-merges", tip, "--not",
                   *landed_refs(team, team.repo)).splitlines())


def work_order_files(team: Team, rec: dict, partners=()) -> list[str]:
    """The files rec's own commits change that its tree still differs on from integration. Its commits are the
    non-merge commits reachable from its HEAD and not landed. With set partners (the other --with members' records),
    a commit drops out only when it is on some partner's own first-parent chain and not on rec's: a member that
    merged a partner's tip,
    as ordered, is then not refused for the partner's files, and every commit it drops is in that partner's own
    files, so the partner's walls check sees it. A commit merged from anywhere else (a lane outside the set, or a
    side branch of rec's own) stays rec's. A fast-forward onto a partner's tip puts the partner's chain on rec's
    first-parent chain too, so git cannot tell the two apart and those commits stay rec's: the member is refused as
    a lone work order would be, and a --no-ff merge is the remedy."""
    head = out(rec["tree"], "rev-parse", "HEAD")
    commits = review_range(team, head, [])
    if partners:
        theirs = set().union(*(_first_parent_commits(team, out(partner["tree"], "rev-parse", "HEAD"))
                               for partner in partners)) - _first_parent_commits(team, head)
        commits = [commit for commit in commits if commit not in theirs]
    own = set(review_files(team, commits))
    return [file for file in changed_files(rec["tree"], team.integration) if file in own]
