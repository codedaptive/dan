from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_approval(team: Team, change_id: str, commit_id: str, how: str, previous: str | None) -> None:
    folder = team.dir / "approvals"
    folder.mkdir(exist_ok=True)
    host.save_record(folder / f"{change_id}.json", {"change_id": change_id, "commit_id": commit_id, "approved": host.now(),
                                               "how": how, "previous": previous})
