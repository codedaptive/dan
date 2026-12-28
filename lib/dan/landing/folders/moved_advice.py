from __future__ import annotations

from dan.landing.checks.set_pins import set_pins
from dan.landing.folders.set_source import set_source
from dan.landing.folders.set_tool_check import set_tool_check_reason
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def moved_advice(ports: LandingPorts, team: Team, rec: dict, advice: str, row: dict | None) -> str:
    if not (record_set := set_source(ports, team, rec)):
        return advice
    if row is None:
        reason = set_tool_check_reason(ports, team, rec, record_set)
    else:
        reason = f"its pin moved{_moved_pins(ports, team, rec['wo'], record_set)}"
    return (f"tool-check not carried: {reason}; run tool-check --set {record_set['name']} "
            "and the request's tests again, then join again")


def _moved_pins(ports: LandingPorts, team: Team, wo: str, record_set: dict) -> str:
    rows = tool_check_rows(ports, team, wo)
    pins = next((row["pins"] for row in reversed(rows)
                 if row.get("set") == record_set["name"] and row.get("pins")), [])
    if not pins:
        return ""
    checked = dict(pin.rsplit("@", 1) for pin in pins)
    try:
        current = [pin.rsplit("@", 1) for pin in set_pins(ports, team, record_set["members"])]
    except RuntimeError:
        return ""
    moved = [f"{label} {checked[label][:12]} -> {commit[:12]}" for label, commit in current
             if checked.get(label, commit) != commit]
    return ": " + ", ".join(moved) if moved else ""
