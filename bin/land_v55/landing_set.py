from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def landing_set(team: Team, zone: str) -> dict | None:
    """The landing set (SPEC v5.5 §17) named in SETS_FILE that holds zone, as {"name", "zones": its member zones in
    the set's landing order}; None when the file is absent or no set holds the zone. Read straight from the file: it
    refuses nothing, so the queue, G6 and would-merge each decide what a set means for them."""
    path = team.dir / host.SETS_FILE
    if not path.is_file():
        return None
    for name, record in host.json.loads(path.read_text()).items():
        zones = [member["zone"] for member in record["members"]]
        if zone in zones:
            return {"name": name, "zones": zones}
    return None
