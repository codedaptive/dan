from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_under_zit_lock(team: Team, change: str, change_id: str, zone: str,
                        cfg: Path) -> tuple[Path, str, codeteam_jj.Landing]:
    """Under the zone's ZIT lock, taken without waiting (exit 3 when held): the squash is still the zone's squash out,
    its approval holds at the commit ID read under the lock, and it lands in the integration folder, onto base when
    integration was behind base (integration_onto_base). Returns the folder, that commit ID and the library's
    Landing."""
    key = f"zone/{zone}"
    with host.ExitStack() as held:
        try:
            held.enter_context(host.codeteam_jj.zit_lock(team.repo, key, lock=host.try_exclusive))
        except BlockingIOError:
            host.die(f"land-change {change}: {key} holds its ZIT lock (zone tests, a join or a squash running); land it "
                "again later", host.GATE)
        if host.zone_squash(team, zone, cfg) != change_id:
            host.die(f"land-change {change}: no zone's squash record holds {change_id}")
        # By change ID, not the revision given: a commit ID given would still name the commit a rework replaced.
        current = host.codeteam_jj.resolve_revision(team.repo, change_id, config=cfg)[1]
        host.check_landing_approval(team, change, change_id, current, cfg)
        folder = host.integration_folder(team, cfg)
        host.integration_onto_base(team, folder, cfg)
        return folder, current, host.codeteam_jj.land(team.repo, folder, team.integration, change_id,
                                                 f"land {change_id} ({key})", config=cfg)
