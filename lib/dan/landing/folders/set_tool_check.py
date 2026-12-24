from __future__ import annotations

from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.set_pins import set_pins
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_tool_check(
    ports: LandingPorts, team: Team, rec: dict, record_set: dict, *, report_failure: bool = False
) -> dict | None:
    head = git(ports, rec["tree"], "rev-parse", "HEAD").stdout.strip()
    rows = [row for row in tool_check_rows(ports, team, rec["wo"]) if "composition" in row]
    try:
        pins, unpinned = set_pins(ports, team, record_set["members"]), None
    except RuntimeError as error:
        pins, unpinned = None, str(error)
    row = next((row for row in reversed(rows) if pins is not None and _current(row, head, pins)), None)
    if row is not None and row.get("exit") == 0:
        return row
    if report_failure:
        print(f"join {rec['wo']}: no passing tool-check --set row for its set's current composition "
              f"{row['composition'] if row else 'unread'}: {unpinned or _why(head, row, rows)}; "
              f"run codeteam-land {team.manifest} tool-check --set {record_set['name']}, then join again")
    return None


def _current(row: dict, head: str, pins: list[str]) -> bool:
    return (row.get("commit") == head and row.get("pins") == pins
            and row.get("composition") == composition_id(pins, row.get("composed_tree", "")))


def _why(head: str, row: dict | None, rows: list[dict]) -> str:
    if row is not None:
        return f"exit {row.get('exit')}"
    if not rows:
        return "no set row"
    if (pin := rows[-1].get("commit")) != head:
        return f"HEAD {head} moved past its pin {pin}"
    return f"the newest row is for composition {rows[-1].get('composition')}"
