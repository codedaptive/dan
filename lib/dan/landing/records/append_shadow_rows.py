import json
from datetime import UTC, datetime

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def append_shadow_rows(ports: LandingPorts, team: Team, rows: list[dict]) -> None:
    at = _now(ports)
    folder = team.root / "results"
    try:
        ports.files.ensure_folder(folder)
        lines = "".join(json.dumps({**row, "at": at}) + "\n" for row in rows)
        ports.files.append(folder / "policy-shadow.jsonl", lines, locked=True)
    except OSError as error:
        ports.emit(f"NOTE: policy-shadow row not written: {error}", file=ports.stderr())


def _now(ports: LandingPorts) -> str:
    return datetime.fromtimestamp(ports.clock.now(), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
