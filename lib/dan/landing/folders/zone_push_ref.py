from dan.landing.shared.line_name import line_name


def zone_push_ref(develop: str, zone: str, base: str | None = None) -> str:
    """The remote branch that holds a zone's tested tip, or with base the one for its replay onto that commit."""
    line = line_name(develop)
    return f"zone/{line}/{zone}" if base is None else f"zone-replay/{line}/{zone}/{base[:12]}"
