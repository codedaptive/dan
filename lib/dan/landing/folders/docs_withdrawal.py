from dan.buildq.read_json import read_json
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_withdrawal(ports: LandingPorts, team: Team, wo: str) -> tuple[str, str] | None:
    for path in sorted(ports.files.glob(team.dir / "withdrawn", "*.json")):
        record = read_json(ports.files, path)
        if not isinstance(record, dict) or record.get("zone") != f"docs:{wo}":
            continue
        change_id, commit = record.get("change_id"), record.get("commit_id")
        if isinstance(change_id, str) and change_id and isinstance(commit, str) and commit:
            return change_id, commit
    return None
