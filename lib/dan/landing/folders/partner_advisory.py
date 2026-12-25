from __future__ import annotations

from dan.landing.folders.sets import partner_side
from dan.landing.shared.commands import out
from dan.model.errors import GitError, ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def partner_advisories(ports: LandingPorts, team: Team, zone: str, wo: str, partners: list[str]) -> list[str]:
    """One line for each partner word (ZONE or ZONE/REQUEST) whose tip is not on the base branch, so the zone's own
    tests will not see its commits (SPEC v5.5 §17). A partner on the base gives none. Advice never blocks a cut: a
    partner whose history cannot be read gives none."""
    base = team.m.get("base", "main")
    lines = []
    for word in partners:
        try:
            tip = out(ports, team.repo, "rev-parse", partner_side(ports, team, word))
            if ports.git_history.is_ancestor(str(team.repo), tip, f"refs/heads/{base}"):
                continue
        except (GitError, ProcessError):
            continue
        partner_zone = word.partition("/")[0]
        lines.append(
            f"partner {word} at {tip} is not on {base}, so {zone}'s zone tests will not see its commits; "
            f"land {partner_zone}'s zone first, or record a landing set with exact members "
            f"(codeteam-land <manifest> set NAME {zone}:{wo} {partner_zone}:<its order>), "
            "each member tested on its own zone at the recorded partner tips (SPEC v5.5 §17)"
        )
    return lines
