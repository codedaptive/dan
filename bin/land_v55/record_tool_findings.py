"""record_tool_findings: the check slot's tm findings filed in a work order's findings file, by Temperare."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

BY = "Temperare"
# On the 1|2|3 scale 1 is a reviewer's "exploitable now, or secrets exposed" (roles/assistants/perkins-land.md:11),
# which a rule hit cannot judge, so every recorded tool finding gets 2.
SEVERITY = 2
REFUSED = "refused by the check slot; sent back to the lead"
TEXT_FIELDS = ("rule", "kind", "path", "what")


def record_tool_findings(team: Team, report: str, wo: str) -> list[str]:
    """Record tm check --json's findings of severity "error" (exactly that string) in findings/<wo>.json as
    <wo>#<n>, by Temperare, in report order, and return the new IDs in that order; every other finding is dropped.

    The caller hands over the report of a tm run that exited 1 or 4, run at the repository top, so each path is
    relative to it; the path is used as given, to name the owning zone (orc when none owns it) and the where.
    A finding is skipped when a Temperare row of the file, one recorded earlier in this call included, has the same
    what and the same path (its where without the last :<line>), so the same hit on another line is recorded once.
    A security finding is recorded open and, after the findings lock is released, raised with security_fix_forward;
    a finding of any other kind is recorded refused and closed at once, its reason that the check slot sent it back.
    The findings file is written only when a row is new.

    Raises ValueError, before taking the lock, so nothing is written or sent, when the report is not JSON, is not an
    object, has no findings list, holds a finding that is not an object, or holds an "error" finding without a str rule, kind, path and what and an int
    line (a bool is not one)."""
    errors = _errors(report)
    new = host.append_findings(team, wo, lambda items: _new_rows(team, errors, wo, items))
    m = f"codeteam-land {team.manifest}"
    for row in new:
        if row["kind"] == "security":
            fix = (f"{m} squash {row['zone']} --fixes {row['id']}" if team.v55
                   else f"{m} land <wo> --fixes {row['id']}")
            host.security_fix_forward(team, row, f"work orders {wo}", fix)
    return [row["id"] for row in new]


def _errors(report: str) -> list[dict]:
    """The report's findings of severity "error", each checked; ValueError on a malformed report or finding."""
    data = host.json.loads(report)
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError("tm report: not an object with a findings list")
    if not all(isinstance(f, dict) for f in data["findings"]):
        raise ValueError("tm report: a finding is not an object")
    errors = [f for f in data["findings"] if f.get("severity") == "error"]
    for f in errors:
        line = f.get("line")
        texts = all(isinstance(f.get(k), str) for k in TEXT_FIELDS)
        if not texts or not isinstance(line, int) or isinstance(line, bool):
            raise ValueError(f"tm report: an error finding needs str {', '.join(TEXT_FIELDS)} and an int line: {f}")
    return errors


def _new_rows(team: Team, errors: list[dict], wo: str, items: list[dict]) -> list[dict]:
    """The rows for errors not already in items or made earlier in this call, numbered on from items."""
    time = host.now()
    new = []
    for f in errors:
        what = f"Reason: {f['rule']} {f['what']}"
        if any(_same(row, what, f["path"]) for row in items + new):
            continue
        new.append(_row(team, f, wo, f"{wo}#{len(items) + len(new) + 1}", time, what))
    return new


def _same(row: dict, what: str, path: str) -> bool:
    """row is Temperare's, with this what, at this path."""
    return row.get("by") == BY and row.get("what") == what and row["where"].rsplit(":", 1)[0] == path


def _row(team: Team, f: dict, wo: str, fid: str, time: str, what: str) -> dict:
    """The findings row for tm finding f."""
    security = f["kind"] == "security"
    return {"id": fid, "time": time, "by": BY, "also": [], "feature": wo, "wos": [wo],
            "zone": host.owning_zone(team.zones, f["path"], host.in_scope) or "orc",
            "where": f"{f['path']}:{f['line']}", "severity": SEVERITY, "kind": f["kind"], "what": what,
            "belongs": None, "fixed_by": None, "state": "open" if security else "refused",
            "closed": None if security else time, "reason": None if security else REFUSED}
