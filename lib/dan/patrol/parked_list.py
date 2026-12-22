"""The daily patrol line for work orders held on purpose."""
from dan.patrol.quiet_wakes import quiet_wakes
from dan.policy.unanswered_requests import DAY_S


def parked_list(records: list[dict], last: float | None, now: float) -> str | None:
    if last is not None and now - last < DAY_S:
        return None
    entries = []
    for rec in sorted((r for r in records if "held" in r), key=lambda r: r.get("wo", "")):
        held = rec["held"]
        entries.append(
            f"{rec.get('wo', '')} ({rec.get('zone', '')}, since "
            f"{held.get('at', '')[:16].replace('T', ' ')}): {held.get('because', '')}"
        )
    return "HELD ON PURPOSE: " + quiet_wakes("; ".join(entries)) if entries else None
