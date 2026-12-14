from __future__ import annotations

host: object


def append_published_row(team: Team, row: dict) -> None:
    path = team.dir / host.PUBLISHED_FILE
    try:
        rows = path.open("rb")
    except FileNotFoundError:
        pass
    else:
        with rows:
            for line in rows:
                try:
                    old = host.json.loads(line)
                except ValueError:
                    continue
                if (isinstance(old, dict) and old.get("change_id") == row["change_id"]
                        and old.get("commit") == row["commit"]):
                    return
    with path.open("a") as log:
        log.write(host.json.dumps(row) + "\n")
