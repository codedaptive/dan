"""g7_fix_forward: file a G7 failure no squash lies on as a fix-forward finding, and send its one REQUEST."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_fix_forward(team: Team, rec: dict, where: str, failure: str) -> str:
    """A G7 failure at where (`<path>:<line>`) whose path no squash of the landing rec changes a line on goes to the
    path's fix-forward owner (fix_forward_owner: orc when no zone holds it or zones tie). It is filed by "G7" in
    findings/<first member's change ID>.json (a batch record has no change ID of its own) with the fields
    change_finding writes, and the owner's coordinator gets one REQUEST starting `FIX-FORWARD <id> |`, so Team.notify
    logs it and finding-drop can withdraw it. An open G7 finding with the same where (a G7 rerun's verdict) is the
    answer instead: no row and no message. Returns the finding's id."""
    owner = host.fix_forward_owner(team, where.rsplit(":", 1)[0])
    members = host.landing_members(rec)
    key = members[0]["change_id"]
    existing = []

    def build(items: list[dict]) -> list[dict]:
        existing.extend(f["id"] for f in host.all_findings(team)
                        if f.get("by") == "G7" and f.get("where") == where and f.get("state") == "open")
        if existing:
            return []
        return [{"id": f"{key}#{len(items) + 1}", "time": host.now(), "by": "G7", "also": [], "feature": key,
                 "change_id": key, "commit": members[0]["commit"], "wos": [], "zone": owner, "where": where,
                 "severity": 2, "kind": "test", "what": failure, "belongs": "", "state": "open", "fixed_by": None,
                 "closed": None, "reason": None}]

    rows = host.append_findings(team, key, build)
    if not rows:
        print(f"{where}: fix-forward {existing[0]} is open for it; no second fix-forward is sent")
        return existing[0]
    fid = rows[0]["id"]
    m = f"codeteam-land {team.manifest}"
    team.notify(host.zone_coordinator(team, owner), "REQUEST",
                f"FIX-FORWARD {fid} | zone {owner} | landing {', '.join(member['change_id'] for member in members)} | "
                f"{where} failed in G7: {failure} | No squash in the landing changes a line on its path, so nothing "
                "goes back and the landing lands through G8; it is fixed forward in the zone's next squash: "
                f"{m} squash {owner} --fixes {fid}. Not real: {m} finding-drop {fid} --reason <why>.")
    print(f"no squash in the batch lies on {where}'s path: back to zone/{owner} as {fid}")
    return fid
