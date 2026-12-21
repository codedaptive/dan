from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

BY_HAND_G7 = "by-hand-g7"


def by_hand_g7(ports: LandingPorts, team: Team, commit: str) -> dict | None:
    """The by-hand G7 record ccwuji holds for commit (`ccwuji evidence add by-hand-g7 <commit> --detail <tool fault>
    --file <output file>`), as {"fault": <detail>, "file": <attached file's name>}, either "" when the record lacks
    it; None when no such record is held. A failed read of ccwuji's list is raised as the JjError it is."""
    command = getattr(ports.history.wuji, "command", None)
    if command is None:
        return None
    answer = command(["evidence", "list", commit], team.repo)
    records = [
        record for record in (answer.get("records") if isinstance(answer, dict) else None) or []
        if isinstance(record, dict) and record.get("name") == BY_HAND_G7
    ]
    if not records:
        return None
    found = [
        {"fault": str(record.get("detail") or "").strip(), "file": _file_name(record.get("file"))}
        for record in records
    ]
    return next((entry for entry in found if entry["fault"] and entry["file"]), found[0])


def by_hand_complete(ports: LandingPorts, team: Team, commit: str) -> bool:
    found = by_hand_g7(ports, team, commit)
    return bool(found and found["fault"] and found["file"])


def _file_name(file: object) -> str:
    return str(file.get("name") or "").strip() if isinstance(file, dict) else ""
