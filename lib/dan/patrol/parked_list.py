"""parked_list: the daily patrol line for work orders held on purpose."""
from dan.policy.unanswered_requests import DAY_S

from .quiet_wakes import quiet_wakes


def parked_list(records: list[dict], last: float | None, now: float) -> str | None:
    """The HELD ON PURPOSE line, or None within a day of the last one or with nothing held."""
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
