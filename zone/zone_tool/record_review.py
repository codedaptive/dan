"""Record one review's verdict and findings in a worktree's test guards' state file."""
from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool._guards_save import _guards_save
from zone_tool.guards_lock import guards_lock
from zone_tool.now import now


def record_review(folder, review: dict, *, zone: str, wo: str) -> dict:
    """Append `review` as one row of the guard file's "reviews" list and return the row.

    Every stored finding carries `owner` (the zone) and `wo` (the work order) beside its own fields; the row is
    `security` when it has findings and every one is of kind "security". A guard file that cannot be read or
    parsed raises rather than being replaced, so earlier reviews are never dropped.
    """
    findings = [
        {
            "where": f["where"],
            "reason": f["reason"],
            "kind": f.get("kind"),
            "text": f["text"],
            "severity": f.get("severity"),
            "owner": zone,
            "wo": wo,
        }
        for f in review["findings"]
    ]
    row = {
        "unit": " ".join(review["unit"].split()),
        "review": review["review"],
        "verdict": review["verdict"],
        "security": bool(findings) and all(f["kind"] == "security" for f in findings),
        "findings": findings,
        "time": now().isoformat(timespec="seconds"),
    }
    with guards_lock(folder):
        g = _guards_load_strict(folder)
        g.setdefault("reviews", []).append(row)
        _guards_save(folder, g)
    return row
