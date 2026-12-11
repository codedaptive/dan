# entry_members: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def entry_members(entry: dict) -> list[tuple[str, str]]:
    return [(w, t) for w, t in entry["tips"]] if "tips" in entry else [(entry["wo"], entry["tip"])]
