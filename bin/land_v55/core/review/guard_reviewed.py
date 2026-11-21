# guard_reviewed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def guard_reviewed(team: Team, name: str, reviewer: str) -> None:
    """Accept a pending Stage 3 verdict, or the guard's per-zone move-over backlog verdict."""
    with Lock(team):
        p = team.dir / "reviews" / f"{safe(name)}.json"
        row = json.loads(p.read_text()) if p.exists() else {}
        if row.get("stage") == 3 and row.get("state") == "pending" and row["reviewers"].get(reviewer) == "pending":
            stage3_verdict(team, p, row, reviewer)
            return
        guard = team.c("kong", team.m.get("guard", "Kong"))
        if reviewer == guard and name.startswith("backlog-") and row.get("state") == "pending" and "to" in row:
            row.update(state="reviewed", reviewed_at=row["to"], by=reviewer, time=now())
            p.write_text(json.dumps(row, indent=1) + "\n")
            print(f"{name}: reviewed at {row['to']} by {reviewer}")
            return
        die(f"{name} is not waiting for a Stage 3 review by {reviewer}")
