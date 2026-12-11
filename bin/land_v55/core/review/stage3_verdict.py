# stage3_verdict: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage3_verdict(team: Team, path: Path, row: dict, reviewer: str) -> None:
    findings = verdict_findings(team, row["wo"], reviewer, row["requested"])
    # Findings this reviewer filed on another member of the set during this review (finding_work_orders, D390).
    partners = {o["wo"]: found for o in row.get("with", [])
                if (found := verdict_findings(team, o["wo"], reviewer, row["requested"]))}
    row["seen"].setdefault(reviewer, []).append(row["tip"])
    row["reviewers"][reviewer] = "findings" if findings else "pass"
    if findings:
        row.update(state="findings", sent_back=now())
        save_record(path, row)
        send_review_back(team, row, findings, reviewer)
    elif all(value == "pass" for value in row["reviewers"].values()):
        accept_stage3(team, row)
    save_record(path, row)
    finish_set_verdict(team, row, partners, reviewer)
    print(f"{row['wo']}: {row['reviewers'][reviewer]} by {reviewer}; {review_entry_notice(team, row['wo'])}"
          + (f"; the set went back with findings on {', '.join(partners)}" if partners else ""))
