from __future__ import annotations

from dan.landing.folders.sets import partner_side
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def partner_ancestry(ports: LandingPorts, team: Team, rec: dict, base: str, name: str) -> str:
    """"; partner <p>'s side holds its commits: run codeteam-land <manifest> join <wo> once, then tool-check --set
    <name>" for the first of rec's partners whose side is in rec's folder history and holds, above base, a commit
    carrying both rec's `Wuji-Zone: <zone>` and `Wuji-Request: <workspace>` trailers; "" when none does."""
    tree = rec["tree"]
    own = {f"Wuji-Zone: {rec['zone']}", f"Wuji-Request: {rec['workspace']}"}
    for partner in ports.request_partners(team, rec["zone"], rec["wo"]):
        side = partner_side(ports, team, partner)
        if git(ports, tree, "merge-base", "--is-ancestor", side, "HEAD", check=False).returncode:
            continue
        log = git(ports, tree, "log", "--format=%(trailers:key=Wuji-Zone,key=Wuji-Request)%x00", side, "--not", base,
                  check=False).stdout
        if any(own <= {line.strip() for line in block.splitlines()} for block in log.split("\0")):
            return (f"; partner {partner}'s side holds its commits: run codeteam-land {team.manifest} join "
                    f"{rec['wo']} once, then tool-check --set {name}")
    return ""
