from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def append_load_log(team: Team, entry: dict) -> None:
    """Append one line to the team's load-failure log (SPEC v5.5 Stage 7 steps 1 and 5, creator #7311)."""
    with (team.dir / host.LOAD_FAILURES_FILE).open("a") as file:
        file.write(host.json.dumps(entry) + "\n")
