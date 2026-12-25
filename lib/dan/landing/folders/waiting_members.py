def waiting_members(members: list[dict]) -> list[dict]:
    """The members their set has not released."""
    return [member for member in members if member.get("outcome") != "released"]
