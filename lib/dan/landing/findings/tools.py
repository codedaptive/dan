"""record_tool_findings: the check slot's findings from Tao's cctao, filed in a work order's findings file, by cctao."""

from __future__ import annotations

import json

from dan.landing.findings.store import append_findings
from dan.landing.owners.paths import fix_forward_owner
from dan.landing.review.routing import security_fix_forward
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

BY = "cctao"
# On the 1|2|3 scale 1 is a reviewer's "exploitable now, or secrets exposed" (roles/assistants/perkins-land.md:11),
# which a rule hit cannot judge, so every recorded tool finding gets 2.
SEVERITY = 2
REFUSED = "refused by the check slot; sent back to the lead"
TEXT_FIELDS = ("rule", "kind", "path", "what")


def record_tool_findings(ports: LandingPorts, team: Team, report: str, wo: str, rules: str) -> list[str]:
    """Record cctao check --json's findings of severity "error" (exactly that string), then one row per covers_nothing
    rule, in findings/<wo>.json as <wo>#<n>, by cctao, in that order, and return the new IDs in that order;
    every other finding is dropped.

    The caller hands over the report of a cctao run that exited 1, 4 or 6, run at the repository top with rules as its
    rule file, each finding's path relative to the repository top; the path is used as given, to name the zone
    (fix_forward_owner: the one zone whose longest entry holds the path, orc when none does or when zones tie) and
    the where, which is <path>:<line>, or the path alone when the line is null.
    A covers_nothing rule is recorded open as kind "rule-file" at rules, the rule file cctao ran with (a path relative
    to the repository top), its zone that file's fix_forward_owner, with no wos: the rule file is at fault, not the
    work order, so the row neither holds the work order nor counts against its first time.
    A row is skipped when a cctao row of the file, one recorded earlier in this call included, has the same
    what and the same path (_row_path: the row's where without its recorded :<line>, or the where itself when its line
    is null), so the same hit on another line is recorded once.
    A security finding is recorded open and, after the findings lock is released, raised with security_fix_forward;
    an error finding of any other kind is recorded refused and closed at once, its reason that the check slot sent
    it back.
    The findings file is written only when a row is new.

    Raises ValueError, before taking the lock, so nothing is written or sent, when the report is not JSON, is not an
    object, has no findings list, holds a finding that is not an object, holds an "error" finding without a str
    rule, kind, path and what and a line that is an int (a bool is not one) or null, or has a covers_nothing that is
    neither absent nor null (no rules) nor a list of objects each with a str rule."""
    errors, uncovered = _checked(report)
    new = append_findings(ports, team, wo, lambda items: _new_rows(ports, team, errors, uncovered, wo, items, rules))
    m = f"codeteam-land {team.manifest}"
    for row in new:
        if row["kind"] == "security":
            fix = f"{m} squash {row['zone']} --fixes {row['id']}" if team.v55 else f"{m} land <wo> --fixes {row['id']}"
            security_fix_forward(ports, team, row, f"work orders {wo}", fix)
    return [row["id"] for row in new]


def _checked(report: str) -> tuple[list[dict], list[str]]:
    """The report's findings of severity "error" and its covers_nothing rules, each checked; ValueError on a
    malformed report, finding or covers_nothing."""
    data = json.loads(report)
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError("cctao report: not an object with a findings list")
    return _errors(data["findings"]), _rules(data.get("covers_nothing"))


def _errors(findings: list) -> list[dict]:
    """The findings of severity "error", each checked; ValueError on a finding that is not an object."""
    if not all(isinstance(f, dict) for f in findings):
        raise ValueError("cctao report: a finding is not an object")
    errors = [f for f in findings if f.get("severity") == "error"]
    for f in errors:
        _check_error(f)
    return errors


def _check_error(f: dict) -> None:
    """ValueError unless error finding f has a str rule, kind, path and what and a line that is an int or null."""
    line = f.get("line", False)
    texts = all(isinstance(f.get(k), str) for k in TEXT_FIELDS)
    if not texts or not (line is None or isinstance(line, int) and not isinstance(line, bool)):
        raise ValueError(
            f"cctao report: an error finding needs str {', '.join(TEXT_FIELDS)} and an int or null line: {f}"
        )


def _rules(covers: object) -> list[str]:
    """The rules of covers_nothing; ValueError unless it is absent, null or a list of objects with a str rule."""
    # Absent or null lists no rule: a run that exits 1 or 4 may carry the key empty, and must still record.
    covers = [] if covers is None else covers
    if not isinstance(covers, list) or not all(isinstance(c, dict) and isinstance(c.get("rule"), str) for c in covers):
        raise ValueError(f"cctao report: covers_nothing needs a list of objects with a str rule: {covers}")
    return [c["rule"] for c in covers]


def _new_rows(
    ports: LandingPorts, team: Team, errors: list[dict], uncovered: list[str], wo: str, items: list[dict], rules: str
) -> list[dict]:
    """The rows for errors, then the uncovered rules at rule file rules, not already in items or made earlier in this
    call, numbered on from items."""
    time = now(ports)
    new = []
    for f in errors:
        what = f"Reason: {f['rule']} {f['what']}"
        if not any(_same(row, what, f["path"]) for row in items + new):
            new.append(_row(ports, team, f, wo, f"{wo}#{len(items) + len(new) + 1}", time, what))
    for rule in uncovered:
        what = f"Reason: {rule} covers nothing"
        if not any(_same(row, what, rules) for row in items + new):
            new.append(_rule_row(ports, team, wo, f"{wo}#{len(items) + len(new) + 1}", time, what, rules))
    return new


def _same(row: dict, what: str, path: str) -> bool:
    """row is a cctao row, with this what, at this path; the line does not count."""
    return row.get("by") == BY and row.get("what") == what and _row_path(row) == path


def _row_path(row: dict) -> str:
    """The path of a cctao row: the where itself when its line is null, the where without `:<line>` when its line
    is an int. A row with no line key was written by the recorder before rows stored the line, which refused a null
    line, so its where is `<path>:<int>`: its path is the where without one trailing `:<digits>`, and a where with
    none is the path whole. Such a row cannot show whether a path ending in `:<digits>` had a line; it is read as
    lined, the only shape that recorder wrote."""
    where = row["where"]
    if "line" not in row:
        path, sep, line = where.rpartition(":")
        return path if sep and line.isascii() and line.isdigit() else where
    return where if row["line"] is None else where.removesuffix(f":{row['line']}")


def _row(ports: LandingPorts, team: Team, f: dict, wo: str, fid: str, time: str, what: str) -> dict:
    """The findings row for cctao finding f."""
    security = f["kind"] == "security"
    where = f["path"] if f["line"] is None else f"{f['path']}:{f['line']}"
    return {
        "id": fid,
        "time": time,
        "by": BY,
        "also": [],
        "feature": wo,
        "wos": [wo],
        "zone": fix_forward_owner(ports, team, f["path"]),
        "where": where,
        "line": f["line"],
        "severity": SEVERITY,
        "kind": f["kind"],
        "what": what,
        "belongs": None,
        "fixed_by": None,
        "state": "open" if security else "refused",
        "closed": None if security else time,
        "reason": None if security else REFUSED,
    }


def _rule_row(ports: LandingPorts, team: Team, wo: str, fid: str, time: str, what: str, rules: str) -> dict:
    """The open rule-file row at rule file rules for a covers_nothing rule; no wos, so it holds no work order."""
    return {
        "id": fid,
        "time": time,
        "by": BY,
        "also": [],
        "feature": wo,
        "wos": [],
        "zone": fix_forward_owner(ports, team, rules),
        "where": rules,
        "line": None,
        "severity": SEVERITY,
        "kind": "rule-file",
        "what": what,
        "belongs": None,
        "fixed_by": None,
        "state": "open",
        "closed": None,
        "reason": None,
    }
