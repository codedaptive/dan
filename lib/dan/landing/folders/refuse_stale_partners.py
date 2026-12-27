from __future__ import annotations

import dan.landing.folders.partners as folders_partners
import dan.landing.folders.sets as folders_sets
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_stale_partners(ports: LandingPorts, team: Team, zone: str, name: str, words: list[str]) -> None:
    problems = []
    steps = []
    for word in words:
        side = folders_sets.partner_side(ports, team, word)
        own = folders_partners.own_zone_work(ports, team, zone, word)
        if not own:
            continue
        equivalent = {
            line[2:] for line in git(ports, team.repo, "cherry", f"refs/heads/zone/{zone}", side).stdout.splitlines()
            if line.startswith("- ")
        }
        stale = [commit for commit in own if commit in equivalent]
        if not stale:
            continue
        partner, slash, wo = word.partition("/")
        holder = f"partner {word}" if slash else f"zone/{partner}'s tip"
        problems.append(
            f"{holder} holds stale copies of {zone}'s commits {', '.join(stale)} "
            f"(zone/{zone} moved after {word} was cut)"
        )
        if slash:
            steps.append(
                f"{partner}'s coordinator joins {word} in its own folder (codeteam-land {team.manifest} join {wo}), "
                "runs the request's tests again and joins again if it moved"
            )
        else:
            steps.append(
                f"{partner}'s coordinator squashes the zone (codeteam-land {team.manifest} squash {partner}) "
                f"so zone/{partner}'s tip moves"
            )
    if problems:
        raise ValueError(
            f"{'; '.join(problems)}; nothing was made; {'; '.join(steps)}, "
            f"then codeteam-land {team.manifest} tool-check --set {name}"
        )
