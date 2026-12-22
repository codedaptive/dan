"""append_findings: add rows to findings/<f>.json under the team's findings lock, the rows built from what is there."""

from __future__ import annotations

import json

from dan.landing.folders.guards import require_v55
from dan.landing.records.notices import finding_receipt
from dan.landing.review.findings import (
    FindingsLock,
    agree_finding,
    load_findings,
    save_findings,
)
from dan.landing.review.publications import published_change
from dan.landing.review.routing import route_finding
from dan.landing.shared.commands import die, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def append_findings(ports: LandingPorts, team: Team, f: str, build) -> list[dict]:
    """Under FindingsLock, load findings/<f>.json, call build with a copy of its rows, append the rows build returns,
    save, and return those rows. build runs under the lock, so ids it numbers from the rows it got (<f>#<len+k>) are
    unique. No rows, no write. A raise from load or build propagates with nothing saved.

    A caller outside codeteam-land can load bin/codeteam-land as a module and call
    land.append_findings(land.Team(manifest, create=False), wo, build)."""
    with FindingsLock(team, ports=ports):
        items = load_findings(team, f, ports=ports)
        rows = build(list(items))
        if rows:
            save_findings(team, f, items + rows, ports=ports)
        return rows


def change_finding(ports: LandingPorts, team: Team, a) -> None:
    """finding under [land] v55: a finding on a published change (a.feature, its ID or a unique prefix), filed as
    <change ID>#<n> in findings/<change ID>.json and sent on by route_finding, which names its routes; stdout is its
    id. On a ccjin team it carries finding_receipt's "receipt" (a receipt id, none, or null when not given).
    --same-as adds the filer to a finding already filed on the change instead."""
    me = ports.session or die(ports, "set CODETEAM_SESSION to your session name")
    if a.wo:
        die(ports, "v5.5 findings name the change, not work orders: drop --wo")
    row = published_change(ports, team, a.feature) or die(ports, f"{a.feature}: not a published change")
    change = row["change_id"]
    if a.same_as:
        agree_finding(team, change, a.same_as, me, ports=ports)
        return
    _check_fields(ports, team, a)
    receipt = finding_receipt(ports, team, a)
    (finding,) = append_findings(
        ports,
        team,
        change,
        lambda items: [
            {
                "id": f"{change}#{len(items) + 1}",
                "time": now(ports),
                "by": me,
                "also": [],
                "feature": change,
                "change_id": change,
                "commit": row["commit"],
                "wos": [],
                "zone": a.zone,
                "where": a.where,
                "severity": a.severity,
                "kind": a.kind,
                "what": a.what,
                "belongs": a.belongs,
                **receipt,
                "state": "open",
                "fixed_by": None,
                "closed": None,
                "reason": None,
            }
        ],
    )
    route_finding(ports, team, finding, me)
    ports.output(finding["id"])


def _check_fields(ports: LandingPorts, team: Team, a) -> None:
    """Die naming every field a new finding lacks, or on a zone that is neither the team's nor orc."""
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if missing:
        die(ports, "finding needs " + ", ".join(f"--{k}" for k in missing))
    if a.zone not in team.zones and a.zone != "orc":
        die(ports, f"unknown zone {a.zone}")


def rekind_finding(ports: LandingPorts, team: Team, a) -> None:
    """finding-rekind <a.id> --kind K [--severity N] [--zone Z]: set the open finding's kind (and severity and zone
    when given), log the change in its "rekinds" list, take its id out of every fix-forward record that batched it
    under the old kind, then send it on by route_finding as the rekinder. stdout is "<id>: <old> -> <new>". A finding
    not filed on a published change (no change_id: validation, recheck, tool and rule rows) is refused, nothing saved."""
    require_v55(ports, "finding-rekind", team)
    me = ports.session or die(ports, "set CODETEAM_SESSION to your session name")
    if a.zone and a.zone not in team.zones and a.zone != "orc":
        die(ports, f"unknown zone {a.zone}")
    with FindingsLock(team, ports=ports):
        row, old = _rekind(ports, team, a, me)
        _unbatch(ports, team, a.id)
    # After the lock: FindingsLock is a non-reentrant flock and the batched routes take it (fix_batch).
    route_finding(ports, team, row, me)
    ports.output(f"{a.id}: {old} -> {a.kind}")


def _rekind(ports: LandingPorts, team: Team, a, me: str) -> tuple[dict, str]:
    """Under the caller's FindingsLock: rekind open finding a.id in its findings file; return the row and its old
    kind."""
    feature = a.id.rsplit("#", 1)[0]
    items = load_findings(team, feature, ports=ports)
    row = next((x for x in items if x["id"] == a.id and x["state"] == "open"), None) or die(ports,
        f"no open finding {a.id}"
    )
    if "change_id" not in row:  # route_finding reads change_id and commit; refuse before anything is saved
        die(ports, f"{a.id} was not filed on a published change; finding-rekind takes a finding on a published change")
    old = row["kind"]
    row["kind"] = a.kind
    if a.severity is not None:
        row["severity"] = a.severity
    if a.zone:
        row["zone"] = a.zone
    row.setdefault("rekinds", []).append({"from": old, "to": a.kind, "by": me, "time": now(ports)})
    save_findings(team, feature, items, ports=ports)
    return row, old


def _unbatch(ports: LandingPorts, team: Team, fid: str) -> None:
    """Under the caller's FindingsLock: remove fid from the fixes of each fix-forward record holding it, written in
    fix_batch's format."""
    for path in sorted(ports.files.glob((team.dir / "fix-forward"), "*.json")):
        record = json.loads(ports.files.read_text(path))
        fixes = record.get("fixes")
        if isinstance(fixes, list) and fid in fixes:
            ports.files.write_text(
                path, json.dumps({**record, "fixes": [i for i in fixes if i != fid]}, indent=2) + "\n"
            )
