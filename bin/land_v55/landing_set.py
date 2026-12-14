from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_set(team: Team, zone: str) -> dict | None:
    """The landing set (SPEC v5.5 §17) named in SETS_FILE that holds zone, as {"name", "zones": its member zones in
    the set's landing order}; None when the file is absent, no set holds the zone, or the zone's squash out names none
    of the set's bound requests (a squash or work orders that cannot be read keep the set). It refuses nothing, so the
    queue, G6 and would-merge each decide what a set means for them."""
    path = team.dir / host.SETS_FILE
    if not path.is_file():
        return None
    for name, record in host.json.loads(path.read_text()).items():
        zones = [member["zone"] for member in record["members"]]
        if zone in zones:
            return {"name": name, "zones": zones} if _bound(team, zone, record["members"]) else None
    return None


def _bound(team: Team, zone: str, members: list[dict]) -> bool:
    """Whether the zone's squash out names one of the members' requests; True when it or its work orders are unread."""
    commit = host.zone_squash_commit(team, zone)
    wos = None if commit is None else host.squash_wos(team.repo, commit)
    return wos is None or bool(set(wos) & {member["wo"] for member in members})
