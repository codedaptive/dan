from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def request_partners(team: Team, zone: str, wo: str) -> list[str]:
    """The request's --with words (SPEC v5.5 §17 step 2): ZONE/REQUEST for a partner request, ZONE for a partner
    zone. Wuji's own answer comes first: the partners `ccwuji status` names in the record's tree. Wuji names no
    partner whose side adds nothing over the base, so when it names none (or the record has no folder, or ccwuji
    refuses) the answer is the partners wo-cut --with wrote in land's record. A request with no record has none."""
    path = team.wo_file(wo)
    if not path.exists():
        return []
    record = host.json.loads(path.read_text())
    return _wuji_partners(record.get("tree")) or record.get("partners") or []


def _wuji_partners(tree: str | None) -> list[str]:
    if not tree or not host.Path(tree).is_dir():
        return []
    try:
        answer = host.codeteam_jj.codeteam_ccwuji(["status"], tree, actor=None)
    except host.codeteam_jj.JjError:
        return []
    # Wuji knows a request by its workspace name, rwt-<wo> (wuji_partner); the word names it by its work order.
    return [f"{p['zone']}/{p['request'].removeprefix('rwt-')}" if p.get("request") else p["zone"]
            for p in answer.get("partners", ())]
