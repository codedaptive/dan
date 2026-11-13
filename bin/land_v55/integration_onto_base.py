from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def integration_onto_base(team: Team, folder: Path, cfg: Path) -> None:
    """Before a landing, put integration on base when its recorded position is behind base's (SPEC v5.5 §8 step 4,
    G8: a refused publish leaves integration on the origin it saw, and origin can move again before the positions are
    accepted). The move and its position are recorded (S-1). Integration off base's line is landed onto as it is; a
    missing or equal position needs nothing."""
    refs = host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}
    base = team.m.get("base", "main")
    integ_ref = f"refs/heads/{team.integration}"
    base_sha, integ = refs.get(f"refs/heads/{base}"), refs.get(integ_ref)
    if base_sha is None or integ is None or base_sha == integ:
        return
    if host.git(team.repo, "merge-base", "--is-ancestor", integ, base_sha, check=False).returncode != 0:
        return
    position = host.codeteam_jj.reset_integration(folder, team.integration, base_sha, config=cfg)
    host.record_positions(team, {integ_ref: position}, "land-change")
    print(f"{team.integration} moved from {integ} onto {base} at {base_sha} before landing "
          "(G6 lands on origin)")
