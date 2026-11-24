# work_order_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def work_order_files(team: Team, rec: dict, partners=()) -> list[str]:
    """The files rec's own commits change that its tree still differs on from integration. With set partners (the
    other --with members' records), a commit reachable from a partner's tip is the partner's, so a member that merged
    a partner's tip, as ordered, is not walled on the partner's files; a commit on the member's own first-parent
    chain stays its own even when a partner merged it (Coord-land order set-partner-merge-walls). A commit of the
    member's that sits on a side branch it merged (second parent) and that a partner also merged is in neither
    member's files."""
    head = out(rec["tree"], "rev-parse", "HEAD")
    commits = review_range(team, head, [out(partner["tree"], "rev-parse", "HEAD") for partner in partners])
    if partners:
        commits += out(team.repo, "rev-list", "--first-parent", "--no-merges", head, "--not",
                       *landed_refs(team, team.repo)).splitlines()
    own = set(review_files(team, list(dict.fromkeys(commits))))
    return [file for file in changed_files(rec["tree"], team.integration) if file in own]
