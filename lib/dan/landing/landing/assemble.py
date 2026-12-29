from __future__ import annotations

from pathlib import Path

import dan.landing.approval.verify as approval_verify
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.batch as landing_batch
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.merge as landing_merge
import dan.landing.landing.waiting as landing_waiting
import dan.landing.publication.reset as publication_reset
from dan.landing.checks.layout_refused import LayoutRefused
from dan.landing.features.store import FeatureStore
from dan.landing.folders.guards import jj_failures
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.landing.lands_with import lands_with
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.shared.commands import CONFLICT, GATE, die, now, out
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

# The fields a single landing's record holds for its squash; a batch record holds them in each member.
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
    a landing set (landing_set, §17) or an open feature (§17A) carries "v55_set": the set's name, or "feature
    <parents>", and is a set member here and after. When a set member is skipped or conflicts, the
    set goes back whole (_set_out): once any of its members had landed, integration is reset once onto the batch's
    base (without `landed`; with it, as below), since a back-out reaches only that far (§11, To before a set), so every landed member comes off and the
    waiting record is removed; the landed members not in the set then land again, in their order, before the later
    members. The set's later members do not land, and each member taken off or left out gets its line, or its
    coordinator's notice (set_left_out). After the last member the change list over base..its position is printed once
    (landing_list, §8 step 2) as the record's "changed"; its caller saves it. Returns integration's folder and it, or
    (None, None) if none stays on.

    With `landed`, the record waiting in LANDING_FILE (§8, "Adding to a landed batch"), the batch starts from its
    members (split_landed) on its "base", and the change IDs given land after them. A set's back-out resets
    integration onto the last landed member's position instead, so landed members are never merged again, and leaves
    `landed` in LANDING_FILE as it was; only the added members not in the set land again. Each record saved keeps
    `landed`'s members and record-level fields ("time" among them), with the added members after them, "position" and
    "changed" over them all and "added" the time saved. (None, None) when no added member stays on."""
    kept, level = ([], {}) if landed is None else split_landed(landed)
    folder, rec, members, base = None, None, list(kept), level.get("base")
    gone: dict[str, tuple[str, str]] = {}
    queue = list(change_ids)
    features = FeatureStore(ports, team).read()
    while queue:
        change_id = queue.pop(0)
        zone = _member_zone(ports, team, change_id, zones)
        if zone is None:
            ports.emit(f"skipped {change_id}: it waits for the next batch")
            continue
        name = lands_with(ports, team, features, zone, change_id)
        if name in gone:
            folders_membership.set_left_out(ports, team, name, gone[name], change_id, zone)
            continue
        outcome = _land_member(ports, team, change_id, zone, name, conflicted)
        if isinstance(outcome, str):
            if name is not None:
                gone[name] = (outcome, change_id)
                members, again = _set_out(ports, team, folder, name, gone[name], members, kept, base, landed)
                queue[:0] = again
            continue
        folder, member = outcome
        members.append(member)
        if base is None:
            base = recorded_positions(ports, team.dir / POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _save(ports, team, base, members, level)
    if len(members) == len(kept):
        return None, None
    return folder, _record(
        base,
        members,
        rec.get("added", rec["time"]),
        landing_membership.landing_list(ports, team, folder, base, members[-1]["position"]),
        level,
    )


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
    """Land one member, counting layout refusals as conflicts rather than deferrals."""
    try:
        folder, current, landing = landing_merge.land_under_zit_lock(ports, team, change_id, change_id, zone)
    except LayoutRefused:
        landing = None
    except SystemExit:
        ports.emit(f"skipped {change_id}: it waits for the next batch")
        return "skipped"
    else:
        if not landing.landed:
            approval_verify.refuse_conflicted_landing(ports, team, change_id, zone, landing, go_on=True)
            landing = None
    if landing is None:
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


def _set_out(
    ports: LandingPorts,
    team: Team,
    folder: Path | None,
    name: str,
    why: tuple[str, str],
    members: list[dict],
    kept: list[dict],
    base: str | None,
    landed: dict | None,
) -> tuple[list[dict], list[str]]:
    """Set `name`'s member was skipped or conflicted (`why`: that outcome and its change ID). When none of the set's
    members after `kept` (the landed record's) had landed: `members` and nothing to land again. Else integration is
    reset once onto the last of `kept`'s position, or `base` with none kept, and its position recorded, each landed
    set member gets its line (set_left_out), LANDING_FILE holds `landed` again as it was (none: it is removed), and
    `kept` is returned with the change IDs of the members after it not in the set, in their order, to land again."""
    if why[0] == "skipped":
        ports.emit(f"skipped set {name}: it waits whole for the next batch")
    added = members[len(kept) :]
    back = [member for member in added if member.get("v55_set") == name]
    if not back:
        return members, []
    onto = kept[-1]["position"] if kept else base
    record_positions(
        ports,
        team,
        {f"refs/heads/{team.integration}": publication_reset.reset_onto(ports, team, folder, onto)},
        "land-change",
    )
    for member in back:
        ports.emit(f"off {team.integration}: {member['change_id']} comes off with set {name}")
        folders_membership.set_left_out(ports, team, name, why, member["change_id"], member["zone"])
    if landed is None:
        ports.files.remove(team.dir / LANDING_FILE, missing_ok=True)
    else:
        save_record(ports, team.dir / LANDING_FILE, landed)
    return list(kept), [member["change_id"] for member in added if member.get("v55_set") != name]


def _save(ports: LandingPorts, team: Team, base: str, members: list[dict], level: dict) -> dict:
    """Save and return the record for the members landed so far, replacing the one land_under_zit_lock wrote."""
    rec = _record(base, members, now(ports), list(dict.fromkeys(f for m in members for f in m["changed"])), level)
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


def add_to_landed(ports: LandingPorts, team: Team, what: str, change: str | None, rec: dict) -> None:
    """land-change while the landing `rec` waits in LANDING_FILE (SPEC v5.5 §8, "Adding to a landed batch"). The
    batch form (`change` None) adds every squash batch_queue holds that is not one of rec's members, in its order
    (approval order, a set whole and in set order), unless "no_build" (published without G7) or a live combined-tests-run
    blocks the add. A live run refuses the batch form with "combined integration tests started at <time>
    (combined-tests-run pid <pid>)", exit 5.
    A dead or pid-less marker counts as absent; when squashes are added, the batch record drops it with that run's
    "g7_failed" and "g7_failures". land_batch lands them after rec's members, which are never merged again; a set
    member that is skipped or conflicts puts integration back on rec's position. Any added: the record keeps rec's
    members and fields, with the added members after them and "added" its time, and waits for one verdict over the
    whole batch (wait_for_verdict). None added: rec and integration stay as they were, exit 2 when any conflicted,
    else 3. A named change, or nothing to add, is refused, exit 5, naming each change that waits, with the record
    unchanged."""
    cleared = without_dead_g7(ports, rec)
    ids = [member["change_id"] for member in landing_membership.landing_members(cleared)]
    if change is None and "no_build" not in cleared:
        if "g7_started" in cleared:
            die(ports, f"{what}: combined integration tests started at {cleared['g7_started']} "
                       f"(combined-tests-run pid {cleared['g7_pid']})")
        with jj_failures(ports, what):
            queue = landing_batch.batch_queue(ports, team)
        landed = set(ids)
        added = {change_id: queue[change_id] for change_id in queue if change_id not in landed}
        if added:
            if cleared is not rec:
                cleared.pop("g7_failed", None)
                cleared.pop("g7_failures", None)
            _add(ports, team, cleared, added)
            return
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
