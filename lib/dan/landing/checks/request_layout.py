from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_key
from dan.landing.checks.layout import layout_refusals
from dan.landing.checks.record import own_commit_files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def request_layout_refusals(ports: LandingPorts, team: Team, top: Path, wo: str | None, base: str) -> list[str]:
    def own() -> list[str]:
        rec = read_json(ports.files, team.wo_file(tool_check_key(ports, team, top, wo)))
        scope = rec.get("paths") if isinstance(rec, dict) else None
        return ["."] if scope == ["."] else own_commit_files(ports, team, top, base, scope)

    return layout_refusals(ports, str(top), base, "HEAD", "HEAD", own)
