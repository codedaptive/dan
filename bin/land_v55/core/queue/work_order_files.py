# work_order_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def work_order_files(team: Team, rec: dict) -> list[str]:
    own = set(review_files(team, review_range(team, out(rec["tree"], "rev-parse", "HEAD"), [])))
    return [file for file in changed_files(rec["tree"], team.integration) if file in own]
