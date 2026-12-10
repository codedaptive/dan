from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def refused_key(team: Team, change_id: str | None) -> str:
    """The 12-hex key a refused zone move is recorded under ("refused@<key>: <error>"): a sha256 of the recorded
    positions (POSITIONS_FILE's refs, None when missing or unreadable), the zone's squash change id (None when it has
    none) and that change's commit (None when there is no change id or it does not resolve to one commit), so a
    publish that re-records the positions, a new squash or the squash at a new commit gives a new key."""
    state = [host.recorded_positions(team.dir / host.POSITIONS_FILE), change_id, _commit(team, change_id)]
    return host.hashlib.sha256(host.json.dumps(state, sort_keys=True).encode()).hexdigest()[:12]


def _commit(team: Team, change_id: str | None) -> str | None:
    if not change_id:
        return None
    try:
        return host.codeteam_jj.resolve_revision(team.repo, change_id)[1]
    except host.codeteam_jj.JjError:
        return None
