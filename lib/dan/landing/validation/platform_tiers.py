from dan.ports.landing import LandingPorts

from .tier import tier_host


def platform_tiers(ports: LandingPorts, tier: dict) -> list[dict]:
    if "platforms" not in tier:
        return [tier]
    base = tier.copy()
    platforms = base.pop("platforms")
    tiers = []
    for name, overrides in platforms.items():
        merged = base | overrides | {"platform": name}
        tier_host(ports, merged)
        tiers.append(merged)
    return tiers
