from dan.landing.folders.partners import member_word
from dan.landing.folders.waiting_members import waiting_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def unjoined_partner_refusal(ports: LandingPorts, team: LandingTeam, zone: str) -> str | None:
    record = ports.zone_set(team, zone)
    for member in waiting_members(record["members"]) if record else []:
        partner, wo = member["zone"], member["wo"]
        if partner != zone and member_word(ports, team, partner, wo) != partner:
            return (
                f"partner {partner} request {wo} has not joined; save and join it "
                f"(codeteam-land {team.manifest} join {wo}), or drop it "
                f"(codeteam-land {team.manifest} folder-remove {wo} --drop --reason TEXT)"
            )
    return None
