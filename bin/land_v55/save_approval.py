from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_approval(team: Team, change_id: str, commit_id: str, how: str, previous: str | None, reviewed: str | None = None,
                  fix: str | None = None) -> None:
    """Write the change's approval at commit_id. reviewed and fix (the commit Kong reviewed and the diff of his fix on it,
    as the text interdiff prints once folded) are written when given; when neither is, a re-record (any how but "review") carries them from
    the record it replaces, and a plain "review" drops them. A record with neither has only the five base keys."""
    record = {"change_id": change_id, "commit_id": commit_id, "approved": host.now(), "how": how, "previous": previous}
    if reviewed is None and fix is None and how != "review":
        replaced = host.approval_record(team, change_id) or {}
        reviewed, fix = replaced.get("reviewed"), replaced.get("fix")
    record.update({key: value for key, value in (("reviewed", reviewed), ("fix", fix)) if value is not None})
    folder = team.dir / "approvals"
    folder.mkdir(exist_ok=True)
    host.save_record(folder / f"{change_id}.json", record)
