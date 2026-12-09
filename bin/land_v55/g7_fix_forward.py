"""g7_fix_forward: file a G7 failure no squash lies on (one off every squash's path, or one that names no place and no
item a squash removed) as a fix-forward finding, and send its one REQUEST. off_path_fix_forward calls this for each
failure owed in OWED_FILE: one that fails on the base too, with its place (filed with the publish, or when no member
lands again), and a placeless one (where None), filed by the next filing: a publish, a send-back, a hold or a
refusal."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def g7_fix_forward(team: Team, rec: dict, where: str | None, failure: str) -> str:
    """File a G7 failure of the landing rec that goes back to no squash, and return the finding's id. With where
    (`<path>:<line>`), no squash changes a line on its path, it fails on the base too and the landing publishes
    (off_path_fix_forward), and it goes to the path's fix-forward owner (fix_forward_owner: orc when no zone holds it or
    zones tie). With where None, the failure names no place and no
    removed item, so it lies on no squash: it goes to orc, filed at where "G7". Either way it is filed by "G7" in
    findings/<first member's change ID>.json (a batch record has no change ID of its own) with the fields
    change_finding writes, holds nothing, and the owner's coordinator gets one REQUEST starting `FIX-FORWARD <id> |`,
    so Team.notify logs it and finding-drop can withdraw it. An open G7 finding for the same failure (a G7 rerun's
    verdict) is the answer instead: no row and no message.
    The same failure is the same where, or, for a placeless one, where "G7" and the same what."""
    owner = "orc" if where is None else host.fix_forward_owner(team, where.rsplit(":", 1)[0])
    place = where or "G7"
    members = host.landing_members(rec)
    key = members[0]["change_id"]
    existing = []

    def build(items: list[dict]) -> list[dict]:
        existing.extend(f["id"] for f in host.all_findings(team)
                        if f.get("by") == "G7" and f.get("state") == "open" and f.get("where") == place
                        and (where is not None or f.get("what") == failure))
        if existing:
            return []
        return [{"id": f"{key}#{len(items) + 1}", "time": host.now(), "by": "G7", "also": [], "feature": key,
                 "change_id": key, "commit": members[0]["commit"], "wos": [], "zone": owner, "where": place,
                 "severity": 2, "kind": "test", "what": failure, "belongs": "", "state": "open", "fixed_by": None,
                 "closed": None, "reason": None}]

    rows = host.append_findings(team, key, build)
    if not rows:
        print(f"{where or failure}: fix-forward {existing[0]} is open for it; no second fix-forward is sent")
        return existing[0]
    fid = rows[0]["id"]
    m = f"codeteam-land {team.manifest}"
    if where is None:
        why = (f"G7 failure that names no place: {failure} | It lies on no squash, so nothing goes back for it and it "
               "holds nothing")
    else:
        why = (f"{where} failed in G7: {failure} | No squash in the landing changes a line on its path and it fails "
               "on the base too, so nothing goes back and the landing lands through G8")
    team.notify(host.zone_coordinator(team, owner), "REQUEST",
                f"FIX-FORWARD {fid} | zone {owner} | landing {', '.join(member['change_id'] for member in members)} | "
                f"{why}; it is fixed forward in the zone's next squash: {m} squash {owner} --fixes {fid}. "
                f"Not real: {m} finding-drop {fid} --reason <why>.")
    if where is None:
        print(f"placeless G7 failure ({failure}): to zone/orc as {fid}")
    else:
        print(f"no squash in the batch lies on {where}'s path: back to zone/{owner} as {fid}")
    return fid
