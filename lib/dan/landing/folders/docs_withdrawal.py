from dan.buildq.read_json import read_json
from dan.landing.approval.records import approval_order
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_withdrawal(ports: LandingPorts, team: Team, wo: str) -> tuple[tuple[bool, bool, float], str, str] | None:
    newest = None
    for path in sorted(ports.files.glob(team.dir / "withdrawn", "*.json")):
        record = read_json(ports.files, path)
        if not isinstance(record, dict) or record.get("zone") != f"docs:{wo}":
            continue
        change_id, commit = record.get("change_id"), record.get("commit_id")
        if isinstance(change_id, str) and change_id and isinstance(commit, str) and commit:
            order = approval_order({"zone": record["zone"], "approved": record.get("time")})
            if newest is None or order > newest[0]:
                newest = order, change_id, commit
    return newest
