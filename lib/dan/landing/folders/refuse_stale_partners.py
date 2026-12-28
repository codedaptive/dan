from __future__ import annotations

import dan.landing.folders.partners as folders_partners
import dan.landing.folders.sets as folders_sets
import dan.landing.moves.publish as moves_publish
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_stale_partners(ports: LandingPorts, team: Team, zone: str, wo: str, name: str, words: list[str]) -> None:
    branch = (f"refs/heads/zone/{zone}" if moves_publish.zone_branch_exists(ports, team, zone)
              else team.m.get("base", "main"))
    problems = []
    steps = []
    for word in words:
        side = folders_sets.partner_side(ports, team, word)
        own = folders_partners.own_zone_work(ports, team, zone, word, branch)
        if not own:
            continue
        equivalent = {
            line[2:] for line in git(ports, team.repo, "cherry", branch, side).stdout.splitlines()
            if line.startswith("- ")
        }
        stale = [commit for commit in own if commit in equivalent]
        if not stale:
            continue
        partner, slash, partner_wo = word.partition("/")
        holder = f"partner {word}" if slash else f"zone/{partner}'s tip"
        problems.append(
            f"{holder} holds stale copies of {zone}'s commits {', '.join(stale)} "
            f"(zone/{zone} moved after {word} was cut)"
        )
        if slash:
            steps.append(
                f"{partner}'s coordinator joins {word} in its own folder "
                f"(codeteam-land {team.manifest} join {partner_wo})"
            )
        else:
            steps.append(
                f"{partner}'s coordinator squashes the zone (codeteam-land {team.manifest} squash {partner}) "
                f"so zone/{partner}'s tip moves"
            )
    if problems:
        raise ValueError(
            f"{'; '.join(problems)}; nothing was made; {'; '.join(steps)}; "
            f"then cut again (codeteam-land {team.manifest} wo-cut {zone} {wo}), "
            f"check the set (codeteam-land {team.manifest} tool-check --set {name}) "
            f"and join (codeteam-land {team.manifest} join {wo})"
        )
