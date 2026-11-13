from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def sent_back_commit(team: Team, change_id: str) -> str | None:
    """The commit ID Kong last sent the change back at (SPEC v5.5 §7.3), or None when it was never sent back."""
    path = team.dir / "sent-back" / f"{change_id}.json"
    return host.json.loads(path.read_text())["commit_id"] if path.is_file() else None
