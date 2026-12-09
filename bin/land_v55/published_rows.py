from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def published_rows(team: Team) -> list[dict]:
    """PUBLISHED_FILE's rows in publish order: {time, commit, change_id, zone, landed}, wos (the work orders of its
    squash: under ccwuji from the Wuji-Request or Request lines of the squash's source commits, under jj from the
    Request lines of its evolog; absent when not read), and no_build for a landing published without G7 (a
    comment-only squash). A row without `landed` counts as landed at its commit."""
    path = team.dir / host.PUBLISHED_FILE
    return [host.json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []
