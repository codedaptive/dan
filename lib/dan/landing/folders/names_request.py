def names_request(members: list[dict], zone: str, wo: str) -> bool:
    return any(member["zone"] == zone and member["wo"] == wo for member in members)
