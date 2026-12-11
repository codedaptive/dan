"""route_finding: send a filed finding on a published change to whoever fixes it (spec v5.5 §9 step 7)."""
from __future__ import annotations

from types import SimpleNamespace

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def route_finding(team: Team, finding: dict, me: str) -> None:
    """Route the filed row `finding` (a finding on change finding["change_id"] at finding["commit"]) as `me`. A
    comment finding joins the zone's docs-only work order (docs_fix_forward, record fix-forward/docs-<zone>.json): the
    one that starts it sends one REQUEST to the guard (stderr instead, when the guard filed it), who cuts a request
    folder for that order (wo-cut), fixes it there and joins it (join), for the zone coordinator's next squash to carry
    up with --fixes for each id in the record; a later one is added to the record with no message. A severity 3 code
    finding (kind neither security nor comment) joins the zone's fix-forward for the day (daily_fix_forward): the one
    that starts it sends one REQUEST to the zone's coordinator naming the record, to go up in one squash with --fixes
    for each id in it, and a later one is added to the record with no message. Any finding on a .md under docs/design/
    or rules/ (spec_doc), and every other finding, sends one REQUEST to the zone's coordinator to fix it forward in the
    zone's next squash (squash --fixes, closed when that squash publishes). A finding of kind security is raised with
    security_fix_forward instead, which also tells the orchestrator when it is not the coordinator; it holds nothing
    (rule 12). The caller must not hold FindingsLock: the batched routes take it (fix_batch)."""
    a = SimpleNamespace(**finding)
    fid = a.id
    m = f"codeteam-land {team.manifest}"
    about = f"change {a.change_id} at {a.commit[:12]}"
    if a.kind == "security":
        host.security_fix_forward(team, finding, about, f"{m} squash {a.zone} --fixes {fid}")
    elif a.kind == "comment" and not host.spec_doc(a.where):
        host.docs_fix_forward(team, a, fid, me, about, f"cuts a request folder for it with {m} wo-cut {a.zone} <wo> "
                              "--goal \"<goal>\" --done \"<done>\", "
                              "fixes its findings there with comment-integrity, commits them (ccwuji save) and runs "
                              f"{m} join <wo>; the zone coordinator's next squash carries it up: {m} squash {a.zone} "
                              f"--fixes {fid}, one --fixes for each id in that record")
    elif a.severity == 3 and a.kind != "comment" and not host.spec_doc(a.where):
        host.daily_fix_forward(team, a, fid, me, about, "A request for a lead; it goes up in one squash: "
                               f"{m} squash {a.zone} --fixes <id> for each id in that record")
    else:
        team.notify(host.zone_coordinator(team, a.zone), "REQUEST",
                    f"FIX-FORWARD {fid} | zone {a.zone} | {about} | sev {a.severity} "
                    f"{a.kind} | {a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                    f" | from {me}. A request for a lead; the fix goes up in the zone's next squash: {m} squash "
                    f"{a.zone} --fixes {fid}. Not real: {m} finding-drop {fid} --reason <why>.")
