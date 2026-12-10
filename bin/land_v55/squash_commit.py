from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def squash_commit(team: Team, change_id: str | None) -> str | None:
    """The squash's commit ID, for approved_commit to match an old-form approval and for refused_key to key on; or
    None when there is no change id or it does not resolve to one commit (no squash, or more than one, carries the
    change), and then only the zone's own unpublished approval matches."""
    if not change_id:
        return None
    try:
        return host.codeteam_jj.resolve_revision(team.repo, change_id)[1]
    except host.codeteam_jj.JjError:
        return None
