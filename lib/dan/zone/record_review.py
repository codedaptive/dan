"""Record one review's verdict and findings in a worktree's test guards' state file."""
import errno
from contextlib import ExitStack

from dan.model.errors import FileError
from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone._guards_save import _guards_save
from dan.zone.guards_lock import guards_lock
from dan.zone.ports import local_time


def record_review(folder, review: dict, *, zone: str, wo: str, ports) -> dict:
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
        "time": local_time(ports.clock).isoformat(timespec="seconds"),
    }
    with ExitStack() as held:
        try:
            held.enter_context(guards_lock(folder, ports=ports))
        except OSError as error:
            if error.errno != errno.ETIMEDOUT:
                raise
            raise FileError(errno.ETIMEDOUT, f"review {row['unit']} verdict {row['verdict']} not recorded, the guard "
                            "lock was held past its deadline; record it again", error.filename) from error
        g = _guards_load_strict(folder, ports=ports)
        g.setdefault("reviews", []).append(row)
        _guards_save(folder, g, ports=ports)
    return row
