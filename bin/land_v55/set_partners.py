from __future__ import annotations

host: object


def set_partners(team: Team, zone: str, members: list[dict], partners: list[str], *, joining: bool) -> list[str]:
    """Resolve given member zones at cut; at join add every other member in landing order. A member whose open
    request's side holds this zone's own work joins as its zone's tip, never absent (SPEC v5.5 §17 step 3)."""
    requests = {member["zone"]: member["wo"] for member in members}
    if not joining:
        return [_member_word(team, other, requests[other]) if (other := word.partition("/")[0]) in requests
                else word for word in partners]
    words = [word for word in partners if word.partition("/")[0] not in requests]
    for other, wo in requests.items():
        if other != zone:
            word = _member_word(team, other, wo)
            words.append(other if host.own_zone_work(team, zone, word) else word)
    return words


def _member_word(team: Team, zone: str, wo: str) -> str:
    path = team.wo_file(wo)
    if path.exists() and host.open_request(host.json.loads(path.read_text()), zone):
        return f"{zone}/{wo}"
    return zone
