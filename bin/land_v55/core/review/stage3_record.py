# stage3_record: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage3_record(team: Team, rec: dict, members: list[dict] | None = None) -> dict:
    p = team.dir / "reviews" / f"{safe(rec['wo'])}.json"
    previous = json.loads(p.read_text()) if p.exists() else {}
    seen = previous.get("seen", {})
    commits = own_commits(team, rec["tip"], [m["tip"] for m in members or [] if m["wo"] != rec["wo"]], [])
    made = tool_made_reason(rec, [out(team.repo, "show", "-s", "--format=%B", commit) for commit in commits])
    want = [] if made else stage3_reviewers(team)
    want = list(dict.fromkeys([*want, *(name for name, result in previous.get("reviewers", {}).items() if result == "findings")]))
    ranges = reviewer_ranges(team, rec, previous, want, members)
    for reviewer in ranges:
        seen.setdefault(reviewer, [])
    return {"stage": 3, "wo": rec["wo"], "zone": rec["zone"], "feature": feature_of(rec), "tip": rec["tip"],
            "tree": rec.get("tree"), "reviewers": {name: "pending" for name in ranges}, "commits": ranges, "seen": seen,
            "requested": now(), "state": "pending" if ranges else "land"}
