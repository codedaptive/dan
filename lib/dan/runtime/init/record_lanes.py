def record_lanes(team: dict, chosen: dict, all_lanes: bool) -> None:
    team["lanes"].update(chosen)
    if all_lanes or not chosen:
        team.pop("lane_subset", None)
    else:
        team["lane_subset"] = sorted(team["lanes"])
