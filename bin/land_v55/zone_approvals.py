from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_approvals(team: Team, zone: str, commit: str | None = None) -> list[tuple[Path, dict]]:
    """The approval records (approval_files) that stand for the zone's squash out: each whose "zone" is zone and that is
    not "published": true, and an old-form record (no "zone" key, keyed by change ID) whose "commit_id" is commit. An
    old-form record matches only at its own commit, so one at an earlier commit of a moved squash goes to Kong again."""
    return [(path, record) for path, record in host.approval_files(team)
            if (record.get("zone") == zone and record.get("published") is not True)
            or ("zone" not in record and commit is not None and record.get("commit_id") == commit)]
