from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def retired_folder_record(team: Team, wo: str) -> tuple[dict, Path | None]:
    """The record folder-remove works from, and the path of <wo>.retired.json when that is where it came from (None
    for a live record). With no live record, a retired record is read instead. Refused for a record with no
    workspace, and for a retired record whose folder was already removed."""
    live = team.wo_file(wo)
    retired = live.with_suffix(".retired.json")
    from_retired = not live.exists() and retired.exists()
    rec = host.json.loads(retired.read_text()) if from_retired else team.wo(wo)
    if "workspace" not in rec:
        host.die(f"{wo} is not a request folder: wo-retire removes it")
    if "removed_by" in rec and from_retired:
        host.die(f"{wo} was already removed by {rec['removed_by']}")
    return rec, retired if from_retired else None
