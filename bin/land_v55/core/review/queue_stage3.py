# queue_stage3: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_stage3(team: Team, recs: list[dict], entry: dict, queued: str) -> dict[str, list[dict]]:
    rows = [stage3_record(team, rec, members=recs) for rec in recs]
    if len(recs) > 1:
        # A --with set lands in one step (Stage 4), so a member is judged beside the others' commits: a docs member
        # describing a code member is true at the set's tip, not at landing (Orc-Tessera #3927, 2026-11-12).
        for rec, row in zip(recs, rows):
            row["with"] = [{"wo": o["wo"], "zone": o["zone"], "tip": o["tip"]} for o in recs if o is not rec]
    requests = {}
    for rec, row in zip(recs, rows):
        rec["queued"] = queued
        team.save_wo(rec)
        (team.dir / "reviews" / f"{safe(rec['wo'])}.json").write_text(json.dumps(row, indent=1) + "\n")
        for reviewer in row["reviewers"]:
            requests.setdefault(reviewer, []).append(dict(row, recipient=reviewer))
    entry["review"] = "pending" if requests else "land"
    (team.dir / "queue" / f"{time.strftime('%Y%m%d-%H%M%S')}-{entry['wo']}.json").write_text(json.dumps(entry, indent=1) + "\n")
    return requests
