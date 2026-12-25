"""The daily patrol line for work orders held on purpose."""
from collections.abc import Callable

from dan.patrol.quiet_wakes import quiet_wakes
from dan.policy.unanswered_requests import DAY_S


def parked_list(records: list[dict], last: float | None, now: float,
                covered: Callable[[dict], bool] | None = None) -> str | None:
    if last is not None and now - last < DAY_S:
        return None
    entries = []
    for rec in sorted(records, key=lambda r: r.get("wo", "")):
        wo, zone = rec.get("wo", ""), rec.get("zone", "")
        if "held" in rec:
            held = rec["held"]
            entries.append(
                f"{wo} ({zone}, since {held.get('at', '')[:16].replace('T', ' ')}): {held.get('because', '')}"
            )
        elif covered is not None and not rec.get("queued") and covered(rec):
            entries.append(f"{wo} ({zone}): covered, kept")
    return "HELD ON PURPOSE: " + quiet_wakes("; ".join(entries)) if entries else None
