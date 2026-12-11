# finish_set_verdict: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def finish_set_verdict(team: Team, row: dict, partners: dict[str, list[dict]], reviewer: str) -> None:
    """After the verdict on row: each set member with findings filed in this review goes back with them, and a work
    order cleared to land with no member sent back releases its queue entry."""
    for wo, found in partners.items():
        partner_review_back(team, wo, found, reviewer, row["wo"])
    if row["state"] == "land" and not partners:
        release_reviewed_entry(team, row["wo"])
