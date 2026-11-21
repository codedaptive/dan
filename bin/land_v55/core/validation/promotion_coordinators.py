# promotion_coordinators: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def promotion_coordinators(team: Team, files: list[str]) -> dict[str, list[str]]:
    reached = set(reach(team, team.repo, files)) if files else set()
    if files:
        reached.add("orc")
    open_zones = {rec["zone"] for _, rec in open_records(team)}
    coordinators = {}
    for zone in sorted(open_zones & reached):
        to = team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}"
        coordinators.setdefault(to, []).append(zone)
    return coordinators
