from __future__ import annotations

import sys
from pathlib import Path

from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.record import append_tool_check, git_stdout, own_diff_hash
from dan.landing.folders.require_own_paths_unmoved import require_own_paths_unmoved
from dan.landing.folders.set_patches_unchanged import set_patches_unchanged
from dan.landing.folders.set_source import set_source
from dan.landing.folders.set_tool_check import set_tool_check
from dan.landing.folders.tool_check_refusal import tool_check_refusal
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.landing.shared.commands import GATE, git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_tool_check(ports: LandingPorts, team: Team, rec: dict) -> dict:
    row = request_tool_check(ports, team, rec, report_failure=True)
    if row is None:
        sys.exit(GATE)
    return row


def request_tool_check(ports: LandingPorts, team: Team, rec: dict, *, report_failure: bool = False) -> dict | None:
    if record_set := set_source(ports, team, rec):
        return set_tool_check(ports, team, rec, record_set, report_failure=report_failure)
    return passing_tool_check(ports, team, rec, report_failure=report_failure)


def passing_tool_check(
    ports: LandingPorts, team: Team, rec: dict, *, key: dict | None = None, report_failure: bool = False
) -> dict | None:
    """The newest tool-check row for the request folder's HEAD^{tree} when its exit is 0, else None (printing why
    with report_failure). With key, the row counts only when key's rules_hash and cctao_version are known and the
    row's rules_hash, cctao_version and added_lines equal key's."""
    tree = Path(rec["tree"])
    head = git(ports, tree, "rev-parse", "HEAD^{tree}").stdout.strip()
    rows = tool_check_rows(ports, team, rec["wo"])
    row = next((row for row in reversed(rows) if row.get("tree") == head), None)
    if row is not None and row.get("exit") == 0 and (key is None or _key_matches(row, key)):
        return row
    if report_failure:
        print(f"join {rec['wo']}: {tool_check_refusal(head, row, rows)}; run codeteam-land {team.manifest} "
              f"tool-check --wo {rec['wo']} in {tree}, then join again")
    return None


def _key_matches(row: dict, key: dict) -> bool:
    return (key["rules_hash"] is not None and key["cctao_version"] is not None
            and all(row.get(name) == key[name] for name in ("rules_hash", "cctao_version", "added_lines")))


def carry_tool_check(ports: LandingPorts, team: Team, rec: dict, row: dict | None) -> bool:
    if row is None:
        return False
    tree = Path(rec["tree"])
    try:
        if "composition" in row:
            lines = set_patches_unchanged(ports, team, rec, row)
            if lines is None:
                return False
            carried = _carried_set_row(ports, tree, row)
        else:
            base = tool_check_base(ports, team, tree)
            lines = require_own_paths_unmoved(ports, team, tree, row["commit"], base, [rec])
            if "own_patch" in row:
                if own_patch_hash(ports, team, tree, base) != row["own_patch"]:
                    return False
            elif own_diff_hash(ports, team, tree, base, rec.get("paths")) != row["own_diff"]:
                return False
            carried = _carried_row(ports, tree, row)
        append_tool_check(ports, team, rec["wo"], carried)
    except (OSError, RuntimeError, KeyError) as e:
        print(f"join {rec['wo']}: tool-check not carried: {e}", file=sys.stderr)
        return False
    for line in lines:
        print(f"join {rec['wo']}: tool-check carried; {line}")
    return True


def _carried_row(ports: LandingPorts, tree: Path, row: dict) -> dict:
    return {"tree": git_stdout(ports, tree, "rev-parse", "HEAD^{tree}"), "own_diff": row["own_diff"],
            **({"own_patch": row["own_patch"]} if "own_patch" in row else {}),
            "exit": row["exit"], **({"mode": row["mode"]} if "mode" in row else {}),
            **{name: row[name] for name in ("rules_hash", "cctao_version", "added_lines") if name in row},
            "commit": git_stdout(ports, tree, "rev-parse", "HEAD"), "time": now(ports),
            "folder": str(tree), "carried_from": row["tree"]}


def _carried_set_row(ports: LandingPorts, tree: Path, row: dict) -> dict:
    head_tree = git_stdout(ports, tree, "rev-parse", "HEAD^{tree}")
    return {**{name: value for name, value in row.items() if name not in ("pins", "pin")},
            "composed_tree": head_tree, "composition": composition_id(row["patches"], head_tree), "tree": head_tree,
            "commit": git_stdout(ports, tree, "rev-parse", "HEAD"), "time": now(ports),
            "folder": str(tree), "carried_from": row["tree"]}
