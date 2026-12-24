def member_changes(members: list[dict]) -> list[str]:
    return list(dict.fromkeys(f for m in members for f in m["changed"]))
