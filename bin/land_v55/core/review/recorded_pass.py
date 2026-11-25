# recorded_pass: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recorded_pass(team: Team, row: dict, reviewer: str) -> bool:
    """`reviewer` passed this Stage 3 row at its current tip, it was not sent back, and the work has not landed."""
    return (row.get("stage") == 3 and row.get("state") != "findings" and row["reviewers"].get(reviewer) == "pass"
            and row["tip"] in row.get("seen", {}).get(reviewer, []) and not landed_rec(team, row["wo"]))
