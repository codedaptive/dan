import dan.landing.folders.partners as folders_partners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def partner_words(ports: LandingPorts, team: Team, wuji: list[dict], recorded: list[str] | None) -> list[str]:
    """Land's partner words from the partners `ccwuji status` names (ZONE, or ZONE/REQUEST without rwt-), else the
    recorded words; a partner request that is not open is named by its zone (partners.member_word)."""
    words = [f"{p['zone']}/{p['request'].removeprefix('rwt-')}" if p.get("request") else p["zone"] for p in wuji]
    named = []
    for word in words or recorded or []:
        partner, slash, request = word.partition("/")
        named.append(folders_partners.member_word(ports, team, partner, request) if slash else word)
    return named
