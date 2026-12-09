"""off_path_fix_forward: file each G7 failure no squash lies on as a fix-forward, in case 1 of SPEC v5.5 §11 "A G7
failure traced to no squash" (it fails on the base too and the landing publishes), and the placeless failures an
earlier send-back left owed to orc ("A failure that names no place, beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def off_path_fix_forward(team: Team, rec: dict, unowned: list[str]) -> None:
    """File each of unowned against rec, in order (g7_fix_forward): at its leading `<path>:<line>`, or with where None
    (to orc) when it names no place. Then each failure rec carries in "g7_placeless", in order: filed with where None
    unless unowned holds it, then removed from rec, the key deleted once the list is empty. When LANDING_FILE holds
    rec (_waits_as), each removal is saved there too, so a filing that raises leaves it and the rest owed on both, and
    a rerun files only them."""
    for failure in unowned:
        where = host.re.match(r"[^\s:]+:\d+", failure)
        host.g7_fix_forward(team, rec, where and where.group(0), failure)
    path = team.dir / host.LANDING_FILE
    save = "g7_placeless" in rec and _waits_as(path, rec)
    while "g7_placeless" in rec:
        owed = rec["g7_placeless"]
        if owed and owed[0] not in unowned:
            host.g7_fix_forward(team, rec, None, owed[0])
        del owed[:1]
        if not owed:
            del rec["g7_placeless"]
        if save:
            host.save_record(path, rec)


def _waits_as(path: Path, rec: dict) -> bool:
    """Whether path holds rec's landing: its members' change IDs and positions, in order, are rec's. A newer landing
    there, or none, is left as it is."""
    def key(record: dict) -> list[tuple]:
        return [(member["change_id"], member.get("position")) for member in host.landing_members(record)]
    return path.exists() and key(host.json.loads(path.read_text())) == key(rec)
