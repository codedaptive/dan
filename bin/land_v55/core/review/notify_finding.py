# notify_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def notify_finding(team: Team, a, fid: str, me: str) -> None:
    guard = team.c("kong", team.m.get("guard", "Kong"))
    to = team.c("orchestrator", "orc")
    route = f"Route to Coord-{a.zone} as a work order"
    if me == guard and a.kind != "security":
        to = to if a.zone == "orc" else f"Coord-{a.zone}"
        route = "Route as a work order"
    if a.kind == "security":
        route = (f"It holds nothing (rule 12): the work it was found in lands and promotes as normal. Route to "
                 f"Coord-{a.zone} as a fix-forward work order")
    team.notify(to, "REQUEST",
                f"FIX-FORWARD {fid} | zone {a.zone} | work orders {', '.join(a.wo)} | sev {a.severity} {a.kind} | "
                f"{a.where}: {a.what}" + (f" | belongs: {a.belongs}" if a.belongs else "") +
                f" | from {me}. {route}; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}. "
                f"Not real: codeteam-land {team.manifest} finding-drop {fid} --reason <why>.")
