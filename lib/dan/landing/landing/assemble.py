from __future__ import annotations

from pathlib import Path

import dan.landing.approval.verify as approval_verify
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.batch as landing_batch
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.merge as landing_merge
import dan.landing.landing.waiting as landing_waiting
import dan.landing.publication.reset as publication_reset
from dan.landing.folders.end_landed_sets import end_landed_sets
from dan.landing.folders.guards import jj_failures
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.landing.batch_exclusions import batch_exclusions
from dan.landing.landing.carried_children import carried_children
from dan.landing.landing.feature_parents import feature_parents
from dan.landing.landing.member_changes import member_changes
from dan.landing.landing.restore_dropped_sets import restore_dropped_sets
from dan.landing.landing.still_landed import still_landed
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.shared.commands import CONFLICT, GATE, die, now, out
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_MEMBER_KEYS = ("change_id", "commit", "zone", "position", "changed", "g6", "v55_set", "no_build")


def split_landed(rec: dict) -> tuple[list[dict], dict]:
    """A waiting record (SPEC v5.5 §8) as its members, in order, and its record-level fields. A batch record's
    members are its "batch" entries and its fields the rest. A single landing's record becomes one member, its
    _MEMBER_KEYS, with the rest (base, time, g7 and any other) its fields. The members are copies."""
    if "batch" in rec:
        return [dict(member) for member in rec["batch"]], {k: v for k, v in rec.items() if k != "batch"}
    return ([{k: rec[k] for k in _MEMBER_KEYS if k in rec}], {k: v for k, v in rec.items() if k not in _MEMBER_KEYS})


def land_batch(
    ports: LandingPorts,
    team: Team,
    change_ids: list[str],
    conflicted: list[str] | None = None,
    zones: dict[str, str] | None = None,
    landed: dict | None = None,
) -> tuple[Path | None, dict | None]:
    """G6 for a batch (SPEC v5.5 §8): land each approved change on integration in the order given, holding no ZIT lock
    (land_under_zit_lock, which writes the member into LANDING_FILE under its zone's landing-hold lock before the merge
    and takes it back out when it does not land, except when its merge raised and integration moved and was not
    backed out: JjError then stops the batch with the member in the record). A member refused there (its approval
    changed or gone, its zone with no
    squash out, its commit moved before the merge: a die) is skipped: it waits for the next batch, with its whole
    landing set when it is in one. A conflicted one goes back to its zone (refuse_conflicted_landing with go_on) with
    integration where it was, and its change ID is appended to `conflicted` when given. Either way the rest go on. After
    each landed member integration's position is recorded and LANDING_FILE holds the record so far, so integration is
    never ahead of base with no record waiting: one landed, the single record ("changed": its own files); more, the
    batch record ({"batch": members, "position", "base", "changed": theirs in order, once, "time"}).

    Each member's zone comes from `zones` ({change_id: zone}, the queue's or a record's) when given, else from the zone
    whose squash out it is now (_member_zone); a member no squash out holds is skipped alone. A member whose zone is in
    a landing set (landing_set, §17) carries "v55_set": the set's name. A skipped or conflicted member takes its set
    and all dependent partners out. A skipped feature child takes its whole feature out, a conflicted one its
    consumers. If any had landed, integration resets once onto the batch's base (with `landed`, as below). Only
    unaffected additions land again, in order, before the remaining queued members.
    Complete sets retire at G6 and their names stay in the waiting record for restoration on back-out.
    After the last member the change list over base..its position is printed once
    (landing_list, §8 step 2) as the record's "changed"; its caller saves it. Returns integration's folder and it, or
    (None, None) if none stays on.

    With `landed`, the record waiting in LANDING_FILE (§8, "Adding to a landed batch"), the batch starts from its
    members (split_landed) on its "base", and the change IDs given land after them. A back-out resets
    integration onto the last landed member's position instead, so landed members are never merged again, and leaves
    `landed` in LANDING_FILE as it was. Each record saved keeps
    `landed`'s members and record-level fields ("time" among them), with the added members after them, "position" and
    "changed" over them all and "added" the time saved. (None, None) when no added member stays on."""
    kept, level = ([], {}) if landed is None else split_landed(landed)
    folder, rec, members, base = None, None, list(kept), level.get("base")
    queue = list(change_ids)
    parents = feature_parents(ports, team)
    commits = {
        cid: landing_integration.zone_squash_commit(ports, team, zones[cid]) for cid in queue if parents and zones
    }
    carried = carried_children(ports, team, commits, parents)
    while queue:
        change_id = queue.pop(0)
        zone = _member_zone(ports, team, change_id, zones)
        if zone is None:
            ports.emit(f"skipped {change_id}: it waits for the next batch")
            continue
        held = folders_membership.landing_set(ports, team, zone)
        name = None if held is None else held["name"]
        outcome = _land_member(ports, team, change_id, zone, name, conflicted)
        if isinstance(outcome, str):
            failed = {"change_id": change_id, "zone": zone, "v55_set": name}
            members, queue = _back_out(
                ports, team, folder, failed, outcome, members, kept, base, landed, queue, zones, carried
            )
            continue
        folder, member = outcome
        members.append(member)
        if base is None:
            base = recorded_positions(ports, team.dir / POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _save(ports, team, base, members, level)
    if len(members) == len(kept):
        return None, None
    record = _record(
        base,
        members,
        rec.get("added", rec["time"]),
        landing_membership.landing_list(ports, team, folder, base, members[-1]["position"]),
        level,
    )
    end_landed_sets(ports, team, members, record)
    return folder, record


def _member_zone(ports: LandingPorts, team: Team, change_id: str, zones: dict[str, str] | None) -> str | None:
    """The member's zone: the one `zones` names when given, else the zone whose squash out the change is now
    (zone_for_squash), None when no zone's is."""
    if zones is not None:
        return zones[change_id]
    try:
        return folders_coordinators.zone_for_squash(ports, team, change_id, f"land-change {change_id}")
    except SystemExit:
        return None


def _land_member(
    ports: LandingPorts, team: Team, change_id: str, zone: str, name: str | None, conflicted: list[str] | None
) -> tuple[Path, dict] | str:
    """Land one member and return its position and changed files."""
    try:
        folder, current, landing = landing_merge.land_under_zit_lock(ports, team, change_id, change_id, zone)
    except SystemExit:
        ports.emit(f"skipped {change_id}: it waits for the next batch")
        return "skipped"
    if not landing.landed:
        approval_verify.refuse_conflicted_landing(ports, team, change_id, zone, landing, go_on=True)
        if conflicted is not None:
            conflicted.append(change_id)
        return "conflicted"
    record_positions(ports, team, {f"refs/heads/{team.integration}": landing.position}, "land-change")
    ports.emit(f"landed {change_id} on {team.integration} at {landing.position}")
    if landing.resolved:
        ports.emit(f"union-resolved: {', '.join(landing.resolved)}")
    changed = [f for f in out(ports, team.repo, "diff", "--name-only", f"{current}^", current).splitlines() if f]
    member = {
        "change_id": change_id,
        "commit": current,
        "zone": zone,
        "position": landing.position,
        "changed": changed,
        **({} if name is None else {"v55_set": name}),
    }
    return folder, member


def _back_out(
    ports: LandingPorts,
    team: Team,
    folder: Path | None,
    failed: dict,
    outcome: str,
    members: list[dict],
    kept: list[dict],
    base: str | None,
    landed: dict | None,
    queue: list[str],
    zones: dict[str, str] | None,
    carried: dict[str, dict[str, str]],
) -> tuple[list[dict], list[str]]:
    added = members[len(kept) :]
    pending = {cid: zone for cid in queue if (zone := _member_zone(ports, team, cid, zones)) is not None}
    excluded = batch_exclusions(ports, team, added, pending, failed, outcome, carried)
    remaining = [cid for cid in queue if cid not in excluded]
    back = [member for member in added if member["change_id"] in excluded]
    if not back:
        return members, remaining
    onto = kept[-1]["position"] if kept else base
    record_positions(
        ports,
        team,
        {f"refs/heads/{team.integration}": publication_reset.reset_onto(ports, team, folder, onto)},
        "land-change",
    )
    for member in back:
        cid = member["change_id"]
        if excluded[cid] is not None:
            ports.emit(f"off {team.integration}: {cid} comes off with its partner {excluded[cid]}")
            continue
        name = failed["v55_set"]
        ports.emit(f"off {team.integration}: {cid} comes off with set {name}")
        folders_membership.set_left_out(ports, team, name, (outcome, failed["change_id"]), cid, member["zone"])
    if landed is None:
        ports.files.remove(team.dir / LANDING_FILE, missing_ok=True)
    else:
        save_record(ports, team.dir / LANDING_FILE, landed)
    again = [member["change_id"] for member in added if member["change_id"] not in excluded]
    return list(kept), again + remaining


def _save(ports: LandingPorts, team: Team, base: str, members: list[dict], level: dict) -> dict:
    """Save and return the record for the members landed so far, replacing the one land_under_zit_lock wrote."""
    rec = _record(base, members, now(ports), member_changes(members), level)
    save_record(ports, team.dir / LANDING_FILE, rec)
    return rec


def _record(base: str, members: list[dict], time: str, changed: list[str], level: dict) -> dict:
    """The waiting record for the members landed so far; with `level`, its fields, the batch and `time` as "added"."""
    if level:
        return {**level, "batch": members, "position": members[-1]["position"], "changed": changed, "added": time}
    if len(members) == 1:
        return {
            **{k: v for k, v in members[0].items() if k != "changed"},
            "base": base,
            "changed": changed,
            "time": time,
        }
    return {"batch": members, "position": members[-1]["position"], "base": base, "changed": changed, "time": time}


def add_to_landed(ports: LandingPorts, team: Team, what: str, change: str | None, rec: dict) -> bool:
    """land-change while the landing `rec` waits in LANDING_FILE (SPEC v5.5 §8, "Adding to a landed batch"). The
    batch form (`change` None) adds every squash batch_queue holds that is not one of rec's members, in its order
    (approval order, a set whole and in set order), unless "no_build" (published without G7) or a live g7-run
    blocks the add. A live run refuses the batch form with "G7 started at <time> (g7-run pid <pid>)", exit 5.
    A dead or pid-less marker counts as absent; when squashes are added, the batch record drops it with that run's
    "g7_failed", "g7_failures", "g7_refused" and "g7_result". land_batch lands them after rec's members,
    which are never merged again; a set
    member that is skipped or conflicts puts integration back on rec's position. Any added: the record keeps rec's
    members and fields, with the added members after them and "added" its time, and waits for one verdict over the
    whole batch (wait_for_verdict). None added: rec and integration stay as they were, exit 2 when any conflicted,
    else 3. A named change, or nothing to add, is refused, exit 5, naming each change that waits, with the record
    unchanged. Returns True.

    Unless a live G7 holds the record, add_to_landed first drops members no longer on integration so they can
    stage again like any approved squash. With none left it removes LANDING_FILE and returns False:
    nothing waits, and land-change goes on as with no landing waiting."""
    cleared = without_dead_g7(ports, rec)
    if "g7_started" not in cleared:
        trimmed = restore_dropped_sets(ports, team, cleared, still_landed(ports, team, cleared))
        if trimmed is None:
            ports.files.remove(team.dir / LANDING_FILE, missing_ok=True)
            return False
        if trimmed is not cleared:
            save_record(ports, team.dir / LANDING_FILE, trimmed)
            cleared = trimmed
    ids = [member["change_id"] for member in landing_membership.landing_members(cleared)]
    if change is None and "no_build" not in cleared:
        if "g7_started" in cleared:
            die(ports, f"{what}: G7 started at {cleared['g7_started']} (g7-run pid {cleared['g7_pid']})")
        with jj_failures(ports, what):
            queue = landing_batch.batch_queue(ports, team)
        landed = set(ids)
        added = {change_id: queue[change_id] for change_id in queue if change_id not in landed}
        if added:
            if cleared is not rec:
                cleared.pop("g7_failed", None)
                cleared.pop("g7_failures", None)
                cleared.pop("g7_refused", None)
                cleared.pop("g7_result", None)
            _add(ports, team, cleared, added)
            return True
    if len(ids) == 1:
        die(ports, f"{what}: {ids[0]} is landed and waits for its verdict: land-verdict {ids[0]} pass|fail")
    die(ports, f"{what}: {' '.join(ids)} are landed and wait for one verdict: land-verdict pass|fail")


def _add(ports: LandingPorts, team: Team, rec: dict, queue: dict[str, str]) -> None:
    """Land queue ({change_id: zone}) after rec's members and leave the whole batch waiting, or exit 2 or 3."""
    conflicted = []
    with jj_failures(ports, "land-change"):
        folder, added = land_batch(ports, team, list(queue), conflicted, queue, landed=rec)
    if added is None:
        raise SystemExit(CONFLICT if conflicted else GATE)
    landing_waiting.wait_for_verdict(ports, team, None, added, folder, "land-change")
