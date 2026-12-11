"""append_tool_check: one row on a work order's tool-check record, checks/<wo>.jsonl in the team's land folder."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def append_tool_check(team: Team, wo: str, row: dict) -> None:
    """Append row as one JSON line to <team.dir>/checks/<wo>.jsonl, the folder made when missing, under the flock on
    checks/.lock (file_lock), so two runs' rows never interleave. Raises OSError when it cannot be written."""
    checks = team.dir / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    with host.file_lock(checks / ".lock"), open(checks / f"{wo}.jsonl", "a") as f:
        f.write(host.json.dumps(row) + "\n")
