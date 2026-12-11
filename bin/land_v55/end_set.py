from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def end_set(team: Team, name: str) -> None:
    """End the landing set NAME: remove its entry from SETS_FILE and print `set NAME: ended`. The caller has checked
    that the set exists."""
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text())
    del sets[name]
    host.save_record(path, sets)
    print(f"set {name}: ended")
