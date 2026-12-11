# work_order_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def work_order_files(team: Team, rec: dict, partners=()) -> list[str]:
    """The files rec's own commits change that its tree still differs on from integration. Its commits are
    own_commits at its HEAD, with partners (the other --with members' records) giving their trees' HEADs: a member
    that merged a partner's tip, as ordered, is then not refused for the partner's files, and every commit it drops
    is in that partner's own files, so the partner's walls check sees it. A hand-made edit rec makes in the merge commit
    itself stays rec's, and so does a commit merged from anywhere else (a lane outside the set, or a side branch of
    rec's own) unless a partner's first-parent chain carries it too. A fast-forward onto a partner's tip keeps the
    partner's commits rec's: the member is refused as a lone work order would be, and a --no-ff merge is the remedy."""
    head = out(rec["tree"], "rev-parse", "HEAD")
    own = set(review_files(team, own_commits(team, head, [out(partner["tree"], "rev-parse", "HEAD")
                                                         for partner in partners], [])))
    return [file for file in changed_files(rec["tree"], team.integration) if file in own]
