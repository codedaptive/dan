"""File squash message findings on the published change, including retries after a later publish."""

import re
from pathlib import Path

from dan.landing.findings.store import append_findings
from dan.landing.owners.paths import fix_forward_owner, path_owner
from dan.landing.review.findings import FINDING_KINDS, FindingsLock, findings_path
from dan.landing.review.routing import route_finding
from dan.landing.shared.commands import now
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

AUTHOR = "squash-fix-forward"
_SEVERITY = re.compile(r"\bsev\s*([1-3])\b")
_ITEM = re.compile(r"^(?:\d+[.)]|\(\d+\)|[-*])(?:\s+|$)")


def file_squash_fix_forwards(ports: LandingPorts, team: LandingTeam, folder: Path, rec: dict, row: dict) -> None:
    """Keep the original squash for its message and the published commit for the finding."""
    try:
        record = {"zone": rec["zone"], "squash": rec["commit"], "commit": row["commit"]}
        pending = _update(ports, team, row["change_id"], record)
    except Exception as error:
        ports.emit(f"squash fix-forwards not kept: {error!r}", file=ports.stderr())
        return
    for change, record in sorted(pending.items()):
        try:
            _, lines = ports.commit_header(folder, record["squash"])
            if _file_lines(ports, team, change, record["commit"], lines, record.get("zone")):
                _update(ports, team, change, None)
        except Exception as error:
            ports.emit(f"squash fix-forwards pending for {change}: {error!r}", file=ports.stderr())


def _update(ports, team, change, record):
    path = team.dir / "squash-fix-forwards.json"
    with FindingsLock(team, ports=ports):
        pending = read_record(ports.files, path, {})
        if record is None:
            pending.pop(change, None)
        else:
            pending[change] = record
        if pending:
            save_record(ports, path, pending)
        else:
            ports.files.remove(path, missing_ok=True)
        return pending


def _items(lines):
    """Read inline findings and lists. An empty header or marker still has a diagnostic line."""
    header = None
    in_block = False
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        marked = line.startswith("FIX-FORWARD:")
        if not marked and not in_block:
            continue
        body = line.removeprefix("FIX-FORWARD:").strip()
        marker = _ITEM.match(body)
        if marker:
            body = body[marker.end():]
        if marked:
            if header is not None:
                yield header, ""
            if not body and not marker:
                header, in_block = number, True
                continue
            in_block = bool(marker)
        elif re.match(r"rwt-\S+:\s", body) or not (
            marker or re.match(r"\S+:\d", body) or _SEVERITY.search(body.partition(": ")[0])
        ):
            # Joined request summaries and Wuji trailers belong to the squash, not the list.
            in_block = False
            continue
        header = None
        yield number, body
    if header is not None:
        yield header, ""


def _file_lines(ports, team, change, commit, lines, zone=None):
    complete = True
    for number, body in _items(lines):
        try:
            filed = _file(ports, team, change, commit, body, zone)
        except Exception as error:
            ports.emit(f"{change} not filed: FIX-FORWARD: {body} (line {number}): {error!r}", file=ports.stderr())
            complete = False
            continue
        # Routing can take the same lock. It runs after append and only for newly saved rows.
        for finding in filed:
            try:
                route_finding(ports, team, finding, AUTHOR)
            except Exception as error:
                ports.emit(f"{finding['id']} filed but not routed: {error!r}", file=ports.stderr())
    return complete


def _file(ports, team, change, commit, body, zone=None):
    head, separator, what = body.partition(": ")
    words = head.split()
    if not words or not (where := words[0].rstrip(",")):
        raise ValueError("missing finding location")
    what = what.strip() if separator else body
    if not what or (not separator and head.endswith(":")):
        raise ValueError("missing finding description")

    def build(items):
        # load_findings treats damaged records as empty. Check again under the append lock before writing.
        if not items and read_record(ports.files, findings_path(team, change), []) != []:
            raise ValueError("expected an empty findings list")
        if any(item.get("line") == body or (item.get("where") == where and item.get("what") in (body, what))
               for item in items):
            return []
        severity = _SEVERITY.search(head)
        kind = next((word for word in words[1:] if word in FINDING_KINDS), "other")
        return [{
            "id": f"{change}#{len(items) + 1}", "time": now(ports), "by": AUTHOR, "also": [],
            "feature": change, "change_id": change, "commit": commit, "wos": [],
            "zone": _owner(ports, team, head, where, zone), "where": where,
            "severity": int(severity[1]) if severity else 3, "kind": kind, "what": what, "line": body,
            "belongs": None, "state": "open", "fixed_by": None, "closed": None, "reason": None,
        }]

    return append_findings(ports, team, change, build)


def _owner(ports, team, head, where, zone=None):
    """A (zone) in the line wins; then the zone that owns the line's path from the repository's top. A path no zone
    owns from the top (one relative to the squash's own zone folder, or none at all) belongs to the squash's zone."""
    for owner in re.findall(r"\(([^()\s]+)\)", head):
        if owner == "orc" or owner in team.zones:
            return owner
    path = where.split(":", 1)[0]
    owner = path_owner(ports, team, path)
    if owner:
        return owner
    if zone in team.zones:
        return zone
    return fix_forward_owner(ports, team, path)
