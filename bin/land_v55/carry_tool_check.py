"""carry_tool_check: a passing tool-check row kept across a join's rebase that left the request's own diff
byte-identical (SPEC v5.5 §5 step 1)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def carry_tool_check(team: Team, rec: dict, row: dict) -> None:
    """After a join that moved the request folder with no conflicts and saved rec with its new zone_boundary: when
    own_diff_hash of the folder against tool_check_base equals row's own_diff, append row for the folder's new HEAD
    (tree, commit and time now, "carried_from" row's tree) to the work order's tool-check record (append_tool_check).
    Otherwise nothing is appended and the lead runs tool-check again. A row that cannot be read or written prints one
    stderr line and is not carried."""
    tree = host.Path(rec["tree"])
    try:
        if host.own_diff_hash(team, tree, host.tool_check_base(team, tree)) != row["own_diff"]:
            return
        host.append_tool_check(team, rec["wo"], {
            "tree": host.git_stdout(tree, "rev-parse", "HEAD^{tree}"), "own_diff": row["own_diff"],
            "exit": row["exit"], "commit": host.git_stdout(tree, "rev-parse", "HEAD"), "time": host.now(),
            "carried_from": row["tree"]})
    except (OSError, RuntimeError, KeyError) as e:
        print(f"join {rec['wo']}: tool-check not carried: {e}", file=host.sys.stderr)
