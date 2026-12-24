"""Review findings."""
from collections.abc import Callable, Iterable
from datetime import datetime
from dan.model.records import Finding


SECURITY = "security"


def finding_holds(finding: Finding) -> bool:
    """False for a security finding (finding["kind"] == "security"), True for any other kind."""
    return finding.get("kind") != SECURITY


def open_test_findings(findings: Iterable[Finding]) -> list[Finding]:
    """The open findings that name a test, except those filed by validation, in their given order."""
    return [fix for fix in findings if fix["state"] == "open" and "test" in fix and fix.get("by") != "validation"]


def lane_review_features(rows: dict[str, dict], wos: list[str], feature: str) -> str:
    """"; <wo> is under review in feature <G>" for each of wos, in order, whose review row is pending under a feature
    other than feature (a row without one is its work order's own feature); "" when there is none."""
    return "".join(f"; {wo} is under review in feature {row.get('feature', wo)}" for wo in wos
                   if (row := rows.get(wo)) and row["state"] == "pending" and row.get("feature", wo) != feature)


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


def validation_log(a: dict, C: str, logs: str = "~/land-check-logs",
                   exists: Callable[[str], bool] | None = None) -> str:
    """Tier a's kept log at C: "<logs>/<C>.log", or "~/land-check-logs/<C>.log" when exists is given and says the
    first is missing; "<host>:" if remote."""
    path = f"{logs}/{C}.log"
    if exists is not None and not exists(path):
        path = f"~/land-check-logs/{C}.log"
    return path if a.get("local") else f"{a['host']}:{path}"
