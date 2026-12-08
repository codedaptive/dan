from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_under_zit_lock(team: Team, change: str, change_id: str, zone: str,
                        cfg: Path) -> tuple[Path, str, codeteam_jj.Landing]:
    """G6 for one squash, holding no ZIT lock and never waiting for the zone's squash command (SPEC v5.5 §8 step 1):
    the zone's squash change ID is read and resolved to its commit (zone_squash_commit), then the change ID is read
    again and must still be change_id (zone_squash; a withdraw and a new squash since the zone was found, or between
    the two reads, refuse, exit 5), its approval holds at that commit ID (under history ccwuji, recorded on it as
    evidence "approval", add_evidence: refused, exit 3, before the integration folder or LANDING_FILE is touched), and
    its commit is read again before integration moves (moved since: refused, exit 5, with nothing moved). The
    integration folder is then put onto base when integration was behind base (integration_onto_base). Then, under the
    zone's landing-hold lock: the squash is written into LANDING_FILE as a member ({change_id, commit, zone}: alone, or
    after the record's members as a batch record keeping its base), its commit is read again (moved since: the member
    leaves the record and is refused, exit 5), and that commit lands in the integration folder. Both refusals for a
    moved commit name the change ID, the approved commit and the current one. A merge that raises or conflicts takes
    the member back out of the record too; a landed one stays until its caller saves the full record. change and
    change_id name the squash in the messages and the merge's description. Returns the folder, that commit ID and the
    library's Landing."""
    key = f"zone/{zone}"
    # Read when G6 takes the squash, not taken from the revision given: a commit given would still name the commit a
    # rework replaced. zone_squash_commit reads the squash's change ID and resolves it to its commit; zone_squash then
    # reads the change ID again. A match means the commit is change_id's: a withdrawn change ID is retired and never
    # returns (SPEC v5.5 §7 step 6). A rework or fold beside this makes a new commit, which needs its own approval:
    # the re-reads below refuse it; a send-back or withdraw after these reads is G8's second read's.
    current = host.zone_squash_commit(team, zone, cfg)
    if current is None or host.zone_squash(team, zone, cfg) != change_id:
        host.die(f"land-change {change}: no zone's squash record holds {change_id}")
    # The approval check takes the approvals lock only to re-read and re-record a kept approval; it runs before the
    # hold because the landing-hold lock is always the last lock taken (§9).
    host.check_landing_approval(team, change, change_id, zone, current, cfg)
    if host.codeteam_jj.history() == "ccwuji":
        host.add_evidence(team, "approval", current, cfg)
    now = host.zone_squash_commit(team, zone, cfg)
    if now != current:
        host.die(_moved(change, change_id, current, now))
    folder = host.integration_folder(team, cfg)
    host.integration_onto_base(team, folder, cfg)
    path = team.dir / host.LANDING_FILE
    with host.landing_hold_lock(team, zone):
        # The member is in the record before the commit is read again, so a zone's move, which re-reads the record
        # under this lock, never rebases a squash G6 has taken; a move that rewrote it first is caught by the read.
        previous = host.json_or_none(path)
        previous = previous if isinstance(previous, dict) else None
        member = {"change_id": change_id, "commit": current, "zone": zone}
        host.save_record(path, member if previous is None else {
            "batch": [*host.landing_members(previous), member],
            **({"base": previous["base"]} if "base" in previous else {})})
        now = host.zone_squash_commit(team, zone, cfg)
        if now != current:
            _restore(path, previous)
            host.die(_moved(change, change_id, current, now))
        try:
            landing = host.codeteam_jj.land(team.repo, folder, team.integration, current,
                                            f"land {change_id} ({key})", config=cfg)
        except BaseException:
            _restore(path, previous)
            raise
        if not landing.landed:
            _restore(path, previous)
    return folder, current, landing


def _restore(path: Path, previous: dict | None) -> None:
    """Take the member back out of the landing record: the record as it was before, or none when there was none."""
    if previous is None:
        path.unlink(missing_ok=True)
    else:
        host.save_record(path, previous)


def _moved(change: str, change_id: str, current: str, now: str | None) -> str:
    """The refusal for a squash whose commit moved after its approval was checked at `current`."""
    return (f"land-change {change}: {change_id} moved from approved commit {current} to "
            f"{now or 'no single visible commit'} since its approval was checked; it waits for the next batch")
