from __future__ import annotations

from functools import partial
from pathlib import Path

import dan.landing.approval.verify as approval_verify
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.cargo as landing_cargo
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.prepare as landing_prepare
import dan.landing.moves.locks as moves_locks
import dan.landing.publication.reset as publication_reset
from dan.buildq.read_json import read_json
from dan.landing.checks.refuse_landing_layout import refuse_landing_layout
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.landing.shadow_gate import shadow_gate
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.records.evidence import add_wuji_evidence as add_evidence
from dan.landing.shared.commands import die, git
from dan.landing.shared.records import save_record
from dan.model.errors import JjError
from dan.model.history import Landing
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def land_under_zit_lock(
    ports: LandingPorts, team: Team, change: str, change_id: str, zone: str
) -> tuple[Path, str, Landing]:
    """Land one squash, returning layout violations to the zone before recording evidence (exit 2).
    Without waiting for the zone's squash command (SPEC v5.5 §8 step 1),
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
    moved commit name the change ID, the approved commit and the current one. A Cargo.lock-only conflict first tries
    regeneration on the merged manifests (SPEC v5.5 §20 step 3). An unresolved conflict takes the member back out
    of the record; a landed one stays until its caller saves the full record. A merge that raises is
    re-raised after integration's ref, read before and after it, is checked (_failed): unmoved, the member leaves the
    record; moved with no earlier member of this landing on integration, integration is backed out onto where it was,
    its position recorded and the member taken out; otherwise, or when the back-out fails, integration's position
    then is recorded, the member stays in the record for `back-out` and JjError is raised (exit 1 through
    jj_failures). change and
    change_id name the squash in the messages and the merge's description. Returns the folder, that commit ID and the
    library's Landing."""
    key = f"zone/{zone}"
    current = landing_integration.zone_squash_commit(ports, team, zone)
    if current is None or landing_integration.zone_squash(ports, team, zone) != change_id:
        die(ports, f"land-change {change}: no zone's squash record holds {change_id}")
    shadow_gate(ports, team, zone, current, partial(
        approval_verify.check_landing_approval, ports, team, change, change_id, zone, current))
    refuse_landing_layout(ports, team, change_id, zone, current)
    add_evidence(ports, team, "approval", current)
    now = landing_integration.zone_squash_commit(ports, team, zone)
    if now != current:
        die(ports, _moved(change, change_id, current, now))
    folder = landing_integration.integration_folder(ports, team)
    landing_prepare.clean_integration_folder(ports, team, folder)
    landing_prepare.integration_onto_base(ports, team, folder)
    path = team.dir / LANDING_FILE
    with moves_locks.landing_hold_lock(ports, team, zone):
        previous = read_json(ports.files, path)
        previous = previous if isinstance(previous, dict) else None
        member = {"change_id": change_id, "commit": current, "zone": zone}
        if previous is None:
            save_record(ports, path, member)
        else:
            members, level = landing_assemble.split_landed(previous)
            save_record(ports, path, {**level, "batch": [*members, member]})
        now = landing_integration.zone_squash_commit(ports, team, zone)
        if now != current:
            _restore(ports, path, previous)
            die(ports, _moved(change, change_id, current, now))
        before = _integration(ports, team)
        try:
            landing = ports.history.land(team.repo, folder, team.integration, current, f"land {change_id} ({key})")
            if not landing.landed:
                landing = landing_cargo.land_on_lock_regen(ports, team, folder, before, current, landing)
        except BaseException as error:
            _failed(ports, team, change, folder, path, previous, before, error)
            raise
        if not landing.landed:
            _restore(ports, path, previous)
    return folder, current, landing


def _integration(ports: LandingPorts, team: Team) -> str:
    """Integration's position now; a missing ref reads as the empty string."""
    return git(
        ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.integration}", check=False
    ).stdout.strip()


def _failed(
    ports: LandingPorts,
    team: Team,
    change: str,
    folder: Path,
    path: Path,
    previous: dict | None,
    before: str,
    error: BaseException,
) -> None:
    """After a merge that raised: integration unmoved, the member leaves the record. Moved (ccwuji can move the ref and
    then stop) with no earlier member of this landing on integration (no record before this member, so `before` is
    ccwuji's origin, the only place `ccwuji back-out` reaches), it is backed out: back on `before`, the member leaves
    the record, the position is recorded and one stderr line names both positions; the caller re-raises. Otherwise
    (earlier members on integration, which a back-out would take off too, or a back-out that failed) integration is
    read again and that position recorded, so the guard does not stop on a move this tool made; the member stays in
    the record with that "position" and, when the record has none, "base", for `back-out`, and JjError is raised
    (exit 1 through jj_failures; a batch stops there rather than skipping the member)."""
    after = _integration(ports, team)
    if after == before:
        _restore(ports, path, previous)
        return
    ref = f"refs/heads/{team.integration}"
    why = "earlier members of this landing are on it"
    if previous is None:
        try:
            position = publication_reset.reset_onto(ports, team, folder, before)
        except (JjError, ValueError) as back:
            why = f"the back-out failed: {back}"
        else:
            _restore(ports, path, previous)
            record_positions(ports, team, {ref: position}, "land-change")
            ports.emit(
                f"land-change {change}: {team.integration} moved to {after} when the merge failed; backed out onto "
                f"{position}",
                file=ports.stderr(),
            )
            return
    now = _integration(ports, team)
    record_positions(ports, team, {ref: now}, "land-change")
    base = (recorded_positions(ports, team.dir / POSITIONS_FILE) or {}).get(f"refs/heads/{team.m.get('base', 'main')}")
    rec = read_json(ports.files, path)
    save_record(ports, path, {**({"base": base} if base else {}), **rec, "position": now})
    # Raised, not die: land_batch takes a SystemExit for a skipped member and would save over this record.
    raise JjError(
        f"{team.integration} is at {now} after the merge failed ({error}) and was not backed out ({why}); take the "
        "landing off with `codeteam-land back-out`"
    ) from error


def _restore(ports: LandingPorts, path: Path, previous: dict | None) -> None:
    """Take the member back out of the landing record: the record as it was before, or none when there was none."""
    if previous is None:
        ports.files.remove(path, missing_ok=True)
    else:
        save_record(ports, path, previous)


def _moved(change: str, change_id: str, current: str, now: str | None) -> str:
    """The refusal for a squash whose commit moved after its approval was checked at `current`."""
    return (
        f"land-change {change}: {change_id} moved from approved commit {current} to "
        f"{now or 'no single visible commit'} since its approval was checked; it waits for the next batch"
    )
