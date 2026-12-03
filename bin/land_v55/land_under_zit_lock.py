from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_under_zit_lock(team: Team, change: str, change_id: str, zone: str,
                        cfg: Path) -> tuple[Path, str, codeteam_jj.Landing]:
    """G6 for one squash, holding no ZIT lock and never waiting for the zone's squash command (SPEC v5.5 §8 step 1):
    the zone's squash change ID is read and resolved to its commit (zone_squash_commit), then the change ID is read
    again and must still be change_id (zone_squash; a withdraw and a new squash since the zone was found, or between
    the two reads, refuse, exit 5), its approval holds at that commit ID, and that commit lands in the integration
    folder, onto base when integration was behind base (integration_onto_base). change and change_id name the squash in the messages and the merge's description.
    Returns the folder, that commit ID and the library's Landing."""
    key = f"zone/{zone}"
    # Read when G6 takes the squash, not taken from the revision given: a commit given would still name the commit a
    # rework replaced. zone_squash_commit reads the squash's change ID and resolves it to its commit; zone_squash then
    # reads the change ID again. A match means the commit is change_id's: a withdrawn change ID is retired and never
    # returns (SPEC v5.5 §7 step 6). A rework or fold beside this makes a new commit,
    # which needs its own approval; a send-back or withdraw after these reads is G8's second read's.
    current = host.zone_squash_commit(team, zone, cfg)
    if current is None or host.zone_squash(team, zone, cfg) != change_id:
        host.die(f"land-change {change}: no zone's squash record holds {change_id}")
    host.check_landing_approval(team, change, change_id, zone, current, cfg)
    folder = host.integration_folder(team, cfg)
    host.integration_onto_base(team, folder, cfg)
    return folder, current, host.codeteam_jj.land(team.repo, folder, team.integration, current,
                                             f"land {change_id} ({key})", config=cfg)
