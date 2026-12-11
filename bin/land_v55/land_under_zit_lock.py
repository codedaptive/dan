from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_under_zit_lock(team: Team, change: str, change_id: str,
                        zone: str) -> tuple[Path, str, codeteam_jj.Landing]:
    """G6 for one squash, holding no ZIT lock and never waiting for the zone's squash command (SPEC v5.5 §8 step 1):
    the zone's squash change ID is read and resolved to its commit (zone_squash_commit), then the change ID is read
    again and must still be change_id (zone_squash; a withdraw and a new squash since the zone was found, or between
    the two reads, refuse, exit 5), its approval holds at that commit ID (recorded on it as evidence "approval",
    add_evidence: refused, exit 3, before the integration folder or LANDING_FILE is touched), and
    its commit is read again before integration moves (moved since: refused, exit 5, with nothing moved). The
    integration folder is then cleaned of build lockfiles, and refused (exit 5, nothing moved or written) when it holds
    any other change (clean_integration_folder), and put onto base when integration was behind base
    (integration_onto_base). Then, under the
    zone's landing-hold lock: the squash is written into LANDING_FILE as a member ({change_id, commit, zone}: alone, or
    after the record's members as a batch record keeping every record-level field of it, split_landed), its commit is
    read again (moved since: the member leaves the record and is refused, exit 5), and that commit lands in the
    integration folder. Both refusals for a
    moved commit name the change ID, the approved commit and the current one. A merge that conflicts takes the member
    back out of the record too; a landed one stays until its caller saves the full record. A merge that raises is
    re-raised after integration's ref, read before and after it, is checked (_failed): unmoved, the member leaves the
    record; moved with no earlier member of this landing on integration, integration is backed out onto where it was,
    its position recorded and the member taken out; otherwise, or when the back-out fails, integration's position
    then is recorded, the member stays in the record for `back-out` and JjError is raised (exit 1 through
    jj_failures). change and
    change_id name the squash in the messages and the merge's description. Returns the folder, that commit ID and the
    library's Landing."""
    key = f"zone/{zone}"
    # Read when G6 takes the squash, not taken from the revision given: a commit given would still name the commit a
    # rework replaced. zone_squash_commit reads the squash's change ID and resolves it to its commit; zone_squash then
    # reads the change ID again. A match means the commit is change_id's: a withdrawn change ID is retired and never
    # returns (SPEC v5.5 §7 step 6). A rework beside this makes a new commit, which needs its own approval:
    # the re-reads below refuse it; a send-back or withdraw after these reads is G8's second read's.
    current = host.zone_squash_commit(team, zone)
    if current is None or host.zone_squash(team, zone) != change_id:
        host.die(f"land-change {change}: no zone's squash record holds {change_id}")
    # The approval check takes the approvals lock only to re-read and re-record a kept approval; it runs before the
    # hold because the landing-hold lock is always the last lock taken (§9).
    host.check_landing_approval(team, change, change_id, zone, current)
    host.add_evidence(team, "approval", current)
    now = host.zone_squash_commit(team, zone)
    if now != current:
        host.die(_moved(change, change_id, current, now))
    folder = host.integration_folder(team)
    host.clean_integration_folder(team, folder)
    host.integration_onto_base(team, folder)
    path = team.dir / host.LANDING_FILE
    with host.landing_hold_lock(team, zone):
        # The member is in the record before the commit is read again, so a zone's move, which re-reads the record
        # under this lock, never rebases a squash G6 has taken; a move that rewrote it first is caught by the read.
        previous = host.json_or_none(path)
        previous = previous if isinstance(previous, dict) else None
        member = {"change_id": change_id, "commit": current, "zone": zone}
        if previous is None:
            host.save_record(path, member)
        else:
            members, level = host.split_landed(previous)
            host.save_record(path, {**level, "batch": [*members, member]})
        now = host.zone_squash_commit(team, zone)
        if now != current:
            _restore(path, previous)
            host.die(_moved(change, change_id, current, now))
        before = _integration(team)
        try:
            landing = host.codeteam_jj.land(team.repo, folder, team.integration, current,
                                            f"land {change_id} ({key})")
        except BaseException as error:
            _failed(team, change, folder, path, previous, before, error)
            raise
        if not landing.landed:
            _restore(path, previous)
    return folder, current, landing


def _integration(team: Team) -> str:
    """Integration's position now; a missing ref reads as the empty string."""
    return host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.integration}",
                    check=False).stdout.strip()


def _failed(team: Team, change: str, folder: Path, path: Path, previous: dict | None, before: str,
            error: BaseException) -> None:
    """After a merge that raised: integration unmoved, the member leaves the record. Moved (ccwuji can move the ref and
    then stop) with no earlier member of this landing on integration (no record before this member, so `before` is
    ccwuji's origin, the only place `ccwuji back-out` reaches), it is backed out: back on `before`, the member leaves
    the record, the position is recorded and one stderr line names both positions; the caller re-raises. Otherwise
    (earlier members on integration, which a back-out would take off too, or a back-out that failed) integration is
    read again and that position recorded, so the guard does not stop on a move this tool made; the member stays in
    the record with that "position" and, when the record has none, "base", for `back-out`, and JjError is raised
    (exit 1 through jj_failures; a batch stops there rather than skipping the member)."""
    after = _integration(team)
    if after == before:
        _restore(path, previous)
        return
    ref = f"refs/heads/{team.integration}"
    why = "earlier members of this landing are on it"
    if previous is None:
        try:
            position = host.reset_onto(team, folder, before)
        except (host.codeteam_jj.JjError, ValueError) as back:
            why = f"the back-out failed: {back}"
        else:
            _restore(path, previous)
            host.record_positions(team, {ref: position}, "land-change")
            print(f"land-change {change}: {team.integration} moved to {after} when the merge failed; backed out onto "
                  f"{position}", file=host.sys.stderr)
            return
    now = _integration(team)
    host.record_positions(team, {ref: now}, "land-change")
    base = (host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}).get(f"refs/heads/{team.m.get('base', 'main')}")
    rec = host.json_or_none(path)
    host.save_record(path, {**({"base": base} if base else {}), **rec, "position": now})
    # Raised, not host.die: land_batch takes a SystemExit for a skipped member and would save over this record.
    raise host.codeteam_jj.JjError(
        f"{team.integration} is at {now} after the merge failed ({error}) and was not backed out ({why}); take the "
        "landing off with `codeteam-land back-out`") from error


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
