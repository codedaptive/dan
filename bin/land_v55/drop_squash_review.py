from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_squash_review(team: Team, change_id: str) -> None:
    """Remove the change's approval and sent-back records, either of which may be absent, so land-change finds no
    approval and show --since-approval has no review to compare with."""
    for folder in ("approvals", "sent-back"):
        (team.dir / folder / f"{change_id}.json").unlink(missing_ok=True)
