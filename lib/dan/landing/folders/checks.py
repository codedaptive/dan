from __future__ import annotations

import json
import sys
from errno import ENOENT
from pathlib import Path

from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.record import append_tool_check, git_stdout, own_diff_hash
from dan.landing.folders.tool_check_refusal import tool_check_refusal
from dan.landing.shared.commands import GATE, git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_tool_check(ports: LandingPorts, team: Team, rec: dict) -> dict:
    row = passing_tool_check(ports, team, rec, report_failure=True)
    if row is None:
        sys.exit(GATE)
    return row


def passing_tool_check(ports: LandingPorts, team: Team, rec: dict, *, report_failure: bool = False) -> dict | None:
    tree = Path(rec["tree"])
    head = git(ports, tree, "rev-parse", "HEAD^{tree}").stdout.strip()
    rows = _rows(ports, team.dir / "checks" / f"{rec['wo']}.jsonl")
    row = next((row for row in reversed(rows) if row.get("tree") == head), None)
    if row is not None and row.get("exit") == 0:
        return row
    if report_failure:
        print(f"join {rec['wo']}: {tool_check_refusal(head, row, rows)}; run codeteam-land {team.manifest} "
              f"tool-check --wo {rec['wo']} in {tree}, then join again")
    return None


def _rows(ports: LandingPorts, path: Path) -> list[dict]:
    """The JSON object lines of path, in file order; none when it is missing."""
    try:
        lines = ports.files.read_text(path).splitlines()
    except OSError as exc:
        if exc.errno != ENOENT:
            raise
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def carry_tool_check(ports: LandingPorts, team: Team, rec: dict, row: dict | None) -> bool:
    """Return False immediately when there is no row to carry from an off-merge folder.
    After a join that moved the request folder with no conflicts and saved rec with its new zone_boundary: when
    the stable own patch IDs match (or own_diff matches for rows without own_patch), append a row for the
    folder's new HEAD (folder, tree, commit and time now, row's mode when it has one, "carried_from" row's tree)
    to the work order's tool-check record
    (append_tool_check) and return True. Otherwise nothing is appended and it returns False: the own diff changed, or
    the row could not be read or written, which also prints one stderr line. A rebase-only join skips this step."""
    if row is None:
        return False
    tree = Path(rec["tree"])
    try:
        base = tool_check_base(ports, team, tree)
        if "own_patch" in row:
            if own_patch_hash(ports, team, tree, base) != row["own_patch"]:
                return False
        elif own_diff_hash(ports, team, tree, base, rec.get("paths")) != row["own_diff"]:
            return False
        append_tool_check(ports, team, rec["wo"], {
            "tree": git_stdout(ports, tree, "rev-parse", "HEAD^{tree}"), "own_diff": row["own_diff"],
            **({"own_patch": row["own_patch"]} if "own_patch" in row else {}),
            "exit": row["exit"], **({"mode": row["mode"]} if "mode" in row else {}),
            "commit": git_stdout(ports, tree, "rev-parse", "HEAD"), "time": now(ports),
            "folder": str(tree), "carried_from": row["tree"]})
    except (OSError, RuntimeError, KeyError) as e:
        print(f"join {rec['wo']}: tool-check not carried: {e}", file=sys.stderr)
        return False
    return True
