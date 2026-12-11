# accept_stage3: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def accept_stage3(team: Team, row: dict) -> None:
    row["state"] = "land"
    for finding in list(all_findings(team)):
        if finding["state"] == "open" and "test" not in finding and finding_holds(finding) \
                and reviewer_finding(finding, row["wo"], row["seen"]):
            update_finding(team, finding["id"], state="closed", reason="fixed before landing", closed=now())
