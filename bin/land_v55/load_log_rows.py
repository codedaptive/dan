from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def load_log_rows(team: Team) -> list[dict]:
    """Every line of the team's load-failure log (SPEC v5.5 Stage 7 steps 1 and 5, creator #7311), oldest first; []
    when there is none yet."""
    path = team.dir / host.LOAD_FAILURES_FILE
    return [host.json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
