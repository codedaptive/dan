"""Review findings."""
from datetime import datetime


def drop_slow(items: list[dict], fid: str, reason: str, by: str, when: str) -> list[dict] | None:
    """`items` with the open follow-up `fid` marked dropped, with the reason, the time and who dropped it; None when
    no follow-up `fid` is open."""
    item = next((x for x in items if x.get("id") == fid and x.get("state") == "open"), None)
    if item is None:
        return None
    item.update(state="dropped", closed=when, reason=reason, dropped_by=by)
    return items


REPEAT_HOURS = 24


def reported_repeat(items: list[dict], zone: str, step: str, when: str, hours: float = REPEAT_HOURS) -> dict | None:
    """The newest follow-up of `zone` closed by a landed report (not dropped) within `hours` before `when` whose slowest
    step is `step`; None when there is none or the times cannot be read."""
    try:
        at = datetime.fromisoformat(when)
    except (TypeError, ValueError):
        return None
    best = None
    for item in items:
        steps = item.get("steps") or []
        if (item.get("zone") != zone or item.get("state") != "closed" or not item.get("closed_by")
                or not steps or steps[0].get("step") != step):
            continue
        try:
            closed = datetime.fromisoformat(item["closed"])
            age = (at - closed).total_seconds()
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= age <= hours * 3600 and (best is None or closed > best[0]):
            best = (closed, item)
    return best[1] if best else None


def validation_log(a: dict, C: str) -> str:
    """The kept log of the run of tier a at C: "~/land-check-logs/<C>.log", prefixed "<host>:" for a remote tier."""
    path = f"~/land-check-logs/{C}.log"
    return path if a.get("local") else f"{a['host']}:{path}"
