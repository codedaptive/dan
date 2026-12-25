_PREFIXES = ("zone/", "zone-replay/", "checkpoint/")


def is_zone_head(branch: str) -> bool:
    return branch.startswith(_PREFIXES)
