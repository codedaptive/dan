from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_under_zit_lock(team: Team, change: str, change_id: str, zone: str,
                        cfg: Path) -> tuple[Path, str, codeteam_jj.Landing]:
    """Under the zone's ZIT lock, taken without waiting (exit 3 when held): the zone's squash out is still change_id
    (zone_squash; a withdraw and a new squash since the zone was found refuse, exit 5), its approval holds at the
    commit ID read under the lock (zone_squash_commit), and that commit lands in the integration folder, onto base when
    integration was behind base (integration_onto_base). change and change_id name the squash in the messages and the
    merge's description. Returns the folder, that commit ID and the library's Landing."""
    key = f"zone/{zone}"
    with host.ExitStack() as held:
        try:
            held.enter_context(host.codeteam_jj.zit_lock(team.repo, key, lock=host.try_exclusive))
        except BlockingIOError:
            host.die(f"land-change {change}: {key} holds its ZIT lock (zone tests, a join or a squash running); land it "
                "again later", host.GATE)
        # Read under the lock, not taken from the revision given: a commit given would still name the commit a rework
        # replaced.
        current = host.zone_squash_commit(team, zone, cfg) if host.zone_squash(team, zone, cfg) == change_id else None
        if current is None:
            host.die(f"land-change {change}: no zone's squash record holds {change_id}")
        host.check_landing_approval(team, change, change_id, zone, current, cfg)
        folder = host.integration_folder(team, cfg)
        host.integration_onto_base(team, folder, cfg)
        return folder, current, host.codeteam_jj.land(team.repo, folder, team.integration, current,
                                                 f"land {change_id} ({key})", config=cfg)
