from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_holds_published(team: Team, zone: str) -> bool:
    """Whether team.repo's zone/<zone> branch already holds the zone's newest published squash: the last of
    published_rows with this zone, landed at its `landed` commit (its `commit` when it has none), is an ancestor of
    refs/heads/zone/<zone> (git merge-base --is-ancestor exits 0). A zone with no such row, a row with neither commit,
    a nonzero exit or an OSError (a missing repo, or git that cannot run) answers False. move_zones_onto and
    move_published_zones drop such a zone's stale published mark, so it moves as a plain move."""
    rows = [row for row in host.published_rows(team) if row.get("zone") == zone]
    landed = rows[-1].get("landed", rows[-1].get("commit")) if rows else None
    if not landed:
        return False
    try:
        return host.git(team.repo, "merge-base", "--is-ancestor", landed, f"refs/heads/zone/{zone}",
                        check=False).returncode == 0
    except OSError:
        return False
