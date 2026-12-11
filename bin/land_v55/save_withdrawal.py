from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_withdrawal(team: Team, rec: dict) -> Path:
    """Save the withdrawal record rec as withdrawn/<its change_id>.json in the team folder; return that path."""
    folder = team.dir / "withdrawn"
    folder.mkdir(exist_ok=True)
    path = folder / f"{rec['change_id']}.json"
    host.save_record(path, rec)
    return path
