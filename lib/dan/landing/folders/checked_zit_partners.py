import sys

from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.folders.set_member import set_member
from dan.landing.folders.unbound_set_refusal import unbound_set_refusal
from dan.landing.folders.unjoined_partner_refusal import unjoined_partner_refusal
from dan.landing.folders.zit_partners import zit_partners
from dan.landing.shared.commands import REFUSED
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def checked_zit_partners(ports: LandingPorts, team: Team, zone: str) -> list[str]:
    member = set_member(ports, team, zone)
    refusal = unjoined_partner_refusal if member else unbound_set_refusal
    if reason := refusal(ports, team, zone):
        print(f"zit {zone}: REFUSED: {reason}")
        sys.exit(REFUSED)
    partners = zit_partners(ports, team, zone) if member else []
    if member and not partners and ports.zone_set(team, zone) is None:
        if retired := retired_zone_set(ports, team, zone):
            print(f"zit {zone}: retired set {retired['name']}: its requests have closed; zit runs {zone} alone")
    return partners
