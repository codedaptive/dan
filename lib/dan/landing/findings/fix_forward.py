from dan.landing.findings.store import append_findings
from dan.landing.folders.coordinators import zone_coordinator
from dan.landing.review.findings import all_findings
from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def fix_forward(
    ports: LandingPorts, team: LandingTeam, *, by: str, key: str, commit: str, owner: str,
    where: str | None, what: str, why: str, kind: str = "test", fix: str | None = None,
) -> tuple[str, bool]:
    place = where or by
    existing = []

    def build(items: list[dict]) -> list[dict]:
        existing.extend(
            f["id"]
            for f in all_findings(team, ports=ports)
            if f.get("by") == by
            and f.get("state") == "open"
            and f.get("where") == place
            and (where is not None or f.get("what") == what)
        )
        if existing:
            return []
        return [
            {
                "id": f"{key}#{len(items) + 1}",
                "time": now(ports),
                "by": by,
                "also": [],
                "feature": key,
                "change_id": key,
                "commit": commit,
                "wos": [],
                "zone": owner,
                "where": place,
                "severity": 2,
                "kind": kind,
                "what": what,
                "belongs": "",
                "state": "open",
                "fixed_by": None,
                "closed": None,
                "reason": None,
            }
        ]

    rows = append_findings(ports, team, key, build)
    if not rows:
        ports.emit(f"{where or what}: fix-forward {existing[0]} is open for it; no second fix-forward is sent")
        return existing[0], False
    fid = rows[0]["id"]
    m = f"codeteam-land {team.manifest}"
    team.notify(
        zone_coordinator(team, owner),
        "REQUEST",
        f"FIX-FORWARD {fid} | zone {owner} | {why}; "
        + (fix or f"it is fixed forward in the zone's next squash: {m} squash {owner} --fixes {fid}")
        + f". Not real: {m} finding-drop {fid} --reason <why>.",
    )
    return fid, True
