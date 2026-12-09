"""hold_target: the change ID and zone of the squash a hold names (land-hold CHANGE, back-out --hold CHANGE)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_target(team: Team, change: str, cfg: object = None, *, what: str) -> tuple[str, str]:
    """The (change ID, zone) of the squash change resolves to, recording nothing. what is the caller's label for its
    messages (`land-hold <change>`, `back-out --hold <change>`). The zone is the one whose squash out it is
    (zone_at_commit, which exits 5 when no zone's is). An unknown name (unknown_revision) names neither a queue entry
    nor a squash: `<change> is not queued`, exit 5. Any other library fault goes to jj_failures: `<what>: <error>`,
    exit 1. cfg is the team's jj config, read here when not given."""
    cfg = host.jj_config(team) if cfg is None else cfg
    with host.jj_failures(what):
        try:
            change_id, commit = host.codeteam_jj.resolve_revision(team.repo, change, config=cfg)
        except host.codeteam_jj.JjError as e:
            if not host.unknown_revision(e):
                raise
            host.die(f"{change} is not queued")
        return change_id, host.zone_at_commit(team, commit, cfg, what)
