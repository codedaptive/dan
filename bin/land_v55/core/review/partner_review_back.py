# partner_review_back: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def partner_review_back(team: Team, wo: str, findings: list[dict], reviewer: str, via: str) -> None:
    """A set member's findings, filed while the reviewer judged `via`: the member's own record says findings, so its
    next land needs a fix (reviewer_ranges), and the set leaves the queue as for findings on `via` itself."""
    path = team.dir / "reviews" / f"{safe(wo)}.json"
    other = json.loads(path.read_text())
    other["reviewers"][reviewer] = "findings"
    other.update(state="findings", sent_back=now())
    seen = other.setdefault("seen", {}).setdefault(reviewer, [])
    if other["tip"] not in seen:
        seen.append(other["tip"])
    save_record(path, other)
    send_review_back(team, other, findings, reviewer, via=via)
