from __future__ import annotations

from pathlib import Path

from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders.set_row_members import set_row_members
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_tool_check(
    ports: LandingPorts, team: Team, rec: dict, record_set: dict, *, report_failure: bool = False
) -> dict | None:
    head_tree, rows, own, unread = _read_inputs(ports, team, rec)
    row = next((row for row in reversed(rows) if unread is None and _current(row, head_tree, own)
                and not _missing(ports, team, record_set, row)), None)
    if row is not None and row.get("exit") == 0:
        return row
    if report_failure:
        print(f"join {rec['wo']}: no passing tool-check --set row for its set's current composition "
              f"{row['composition'] if row else 'unread'}: "
              f"{unread or _why(ports, team, rec, record_set, head_tree, own, row, rows)}; "
              f"run codeteam-land {team.manifest} tool-check --set {record_set['name']}, then join again")
    return None


def set_tool_check_reason(ports: LandingPorts, team: Team, rec: dict, record_set: dict) -> str:
    head_tree, rows, own, unread = _read_inputs(ports, team, rec)
    return unread or _why(ports, team, rec, record_set, head_tree, own, None, rows)


def _read_inputs(ports: LandingPorts, team: Team, rec: dict) -> tuple[str, list[dict], str, str | None]:
    folder = Path(rec["tree"])
    head_tree = git(ports, folder, "rev-parse", "HEAD^{tree}").stdout.strip()
    rows = [row for row in tool_check_rows(ports, team, rec["wo"]) if "composition" in row]
    try:
        own = own_patch_hash(ports, team, folder, tool_check_base(ports, team, folder))
    except RuntimeError as error:
        return head_tree, rows, "", str(error)
    return head_tree, rows, own, None


def _current(row: dict, head_tree: str, own: str) -> bool:
    return ("patches" in row and row["composition"] == composition_id(row["patches"], row.get("composed_tree", ""))
            and row.get("composed_tree") == head_tree and row.get("own_patch") == own)


def _missing(ports: LandingPorts, team: Team, record_set: dict, row: dict) -> list[str]:
    members, unjoined = set_row_members(ports, team, record_set, row)
    return sorted(unjoined - members)


def _why(
    ports: LandingPorts, team: Team, rec: dict, record_set: dict, head_tree: str, own: str, row: dict | None,
    rows: list[dict]
) -> str:
    if row is not None:
        return f"exit {row.get('exit')}"
    if not rows:
        return "no set row"
    newest = rows[-1]
    if "patches" not in newest:
        return "the newest row carries no patches key"
    if newest.get("own_patch") != own:
        return f"the own patch of {rec['zone']}:{rec['wo']} changed"
    if (tree := newest.get("composed_tree")) != head_tree:
        return f"the folder's HEAD tree {head_tree} is not the row's composed tree {tree}"
    if _current(newest, head_tree, own):
        missing = ", ".join(_missing(ports, team, record_set, newest))
        return f"the set's unjoined members {missing} are not in the row"
    return f"the newest row is for composition {newest['composition']}"
