from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def reset_onto(team: Team, folder: Path, origin: str, cfg: Path) -> str:
    """Integration reset in `folder` onto the visible commit of origin's change (SPEC v5.5 §8 steps 1 and 4); returns its
    position. A commit ID recorded earlier can be hidden by a jj rewrite since, and resetting onto it would revive it
    and send its change divergent, so the change's current commit is read first (current_commits). A JjError from that
    read (Divergent included: no visible commit, or more than one) propagates with nothing reset."""
    commit = host.current_commits(folder, [origin], cfg)[0]
    return host.codeteam_jj.reset_integration(folder, team.integration, commit, config=cfg)
