from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def security_fix_forward(team: Team, finding: dict, about: str, fix: str) -> None:
    """Raise a security finding under rule 12: it holds no work. One REQUEST to the zone's coordinator to open a
    fix-forward work order that goes up with `fix`, and, when that coordinator is not the orchestrator, one NOTE to
    the orchestrator that it is recorded open. `about` names what the finding is on (work orders or a change); the
    finding's own record is left as it is."""
    coord = host.zone_coordinator(team, finding["zone"])
    orc = team.c("orchestrator", "orc")
    fid, zone, by = finding["id"], finding["zone"], finding["by"]
    place = f"{finding['where']}: {finding['what']}"
    m = f"codeteam-land {team.manifest}"
    team.notify(coord, "REQUEST",
                f"FIX-FORWARD {fid} | zone {zone} | {about} | sev {finding['severity']} security | {place} | from {by}. "
                f"A security finding holds nothing (rule 12): open a fix-forward work order; it goes up with {fix}. "
                f"Not real: {m} finding-drop {fid} --reason <why>.")
    if coord != orc:
        team.notify(orc, "NOTE",
                    f"SECURITY {fid} | zone {zone} | {about} | sev {finding['severity']} | {place} | from {by}. "
                    f"Recorded open and sent to {coord} as a fix-forward; it holds no work.")
