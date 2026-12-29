from __future__ import annotations

import sys
from pathlib import Path

from dan.landing.checks.context import tool_check_base
from dan.landing.checks.record import append_tool_check, git_stdout, own_diff_hash
from dan.landing.features.child_revision import child_revision
from dan.landing.records.object_rows import read_object_rows
from dan.landing.shared.commands import GATE, git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_tool_check(ports: LandingPorts, team: Team, rec: dict) -> dict:
    tree = Path(rec["tree"])
    head = git(ports, tree, "rev-parse", "HEAD^{tree}").stdout.strip()
    row = next((row for row in reversed(read_object_rows(ports, team.dir / "checks" / f"{rec['wo']}.jsonl"))
                if row.get("tree") == head), None)
    if row is None or row.get("exit") != 0:
        print(f"join {rec['wo']}: no passing tool-check on its last commit's tree; run codeteam-land {team.manifest} "
              f"tool-check --wo {rec['wo']} in {tree}, then join again")
        sys.exit(GATE)
    return row


def carry_tool_check(ports: LandingPorts, team: Team, rec: dict, row: dict) -> bool:
    """After a join that moved the request folder with no conflicts and saved rec with its new zone_boundary: when
    own_diff_hash of the folder against tool_check_base, given rec's paths, equals row's own_diff, append row for the
    folder's new HEAD (tree, commit and time now, "carried_from" row's tree) to the work order's tool-check record
    (append_tool_check) and return True. Otherwise nothing is appended and it returns False: the own diff changed, or
    the row could not be read or written, which also prints one stderr line. Both join paths that rebase call it."""
    tree = Path(rec["tree"])
    try:
        if own_diff_hash(ports, team, tree, tool_check_base(ports, team, tree), rec.get("paths")) != row["own_diff"]:
            return False
        append_tool_check(ports, team, rec["wo"], {
            "tree": git_stdout(ports, tree, "rev-parse", "HEAD^{tree}"), "own_diff": row["own_diff"],
            "exit": row["exit"], "commit": git_stdout(ports, tree, "rev-parse", "HEAD"), "time": now(ports),
            "carried_from": row["tree"], **child_revision(ports, team, rec)})
    except (OSError, RuntimeError, KeyError) as e:
        print(f"join {rec['wo']}: tool-check not carried: {e}", file=sys.stderr)
        return False
    return True
