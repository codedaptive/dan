from __future__ import annotations

host: object


def carry_fixes(team: Team, old: str | None, new: str | None) -> None:
    if not old or not new or old == new:
        return
    path = team.dir / host.FIXES_FILE
    source = f"commit/{old}"
    if not path.is_file() or source not in host.json.loads(path.read_text() or "{}"):
        return
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if source in record:
            record[f"commit/{new}"] = record[source].copy()
            host.save_record(path, record)
