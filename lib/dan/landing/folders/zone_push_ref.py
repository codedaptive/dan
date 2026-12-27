from dan.landing.shared.line_name import line_name


def zone_push_ref(develop: str, zone: str, base: str | None = None, tip: str | None = None) -> str:
    """The remote branch that holds a zone's tested tip, or with base the one for its replay onto that commit,
    or with base and tip the one for that replay alone."""
    line = line_name(develop)
    if base is None:
        return f"zone/{line}/{zone}"
    replay = f"zone-replay/{line}/{zone}/{base[:12]}"
    return replay if tip is None else f"{replay}-{tip[:12]}"
