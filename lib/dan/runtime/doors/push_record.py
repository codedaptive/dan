from dan.runtime.doors.checks import feature_rec


def push_record(team: dict, feature: str, lane: str, new: str, versions: dict[str, str], state: str | None) -> None:
    rec = feature_rec(team, feature)
    if lane not in rec["lanes"]:
        rec["lanes"].append(lane)
    rec["exchange"].append(new)
    rec.setdefault("tool_versions", []).append({"commit": new, "python3": versions["python3"], "git": versions["git"]})
    if state is not None:
        rec["state"] = state
