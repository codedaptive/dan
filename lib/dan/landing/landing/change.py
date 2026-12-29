from __future__ import annotations

import json

import dan.landing.approval.verify as approval_verify
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.batch as landing_batch
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.merge as landing_merge
import dan.landing.landing.set_unapproved as landing_set_unapproved
import dan.landing.landing.waiting as landing_waiting
import dan.landing.moves.publish as moves_publish
from dan.landing.folders.guards import jj_failures, require_landing, require_seat
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import (
    positions_hold,
    record_positions,
    recorded_positions,
)
from dan.landing.shared.commands import CONFLICT, GATE, die, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_land_change(ports: LandingPorts, team, a):
    """G6: land the approved change on integration, which is first put on base when its recorded position is behind
    base's (integration_onto_base). Exit 0 landed (its change list printed), 2 conflicted (the squash
    goes back to its zone), 3 changed since its approval, made before Kong's newer approval of the squash, or its order
    against that approval cannot be shown, 5 refused (among them a change held with land-hold, however held: the
    hold's reason and `land-hold <change_id> --release` are printed, and nothing lands or is recorded).

    A change whose zone is in a landing set (landing_set, §17) lands its whole set as one batch, in set order, as the
    batch form below lands one, when its zone's squash out is still the change named (zone_squash, read again as
    below), every member's squash out is approved and none is held; otherwise it is refused, exit 5, naming the
    change no longer out or the member that waits (a held one with its hold's reason and release command), and
    nothing lands or is recorded.

    A change in an open feature (SPEC v5.5 §17A) lands with every squash of its feature, producers first, or is refused
    the same way (feature_queue).

    A landing waits in LANDING_FILE for land-verdict (G7), with the integration test commands G7 runs printed and kept
    in its record under "g7" (g7_commands). The docs stamp is first committed onto integration (stamp_in_landing, §8
    step 4). A comment-only squash (comment_only_squash, §8 step 5) does not wait when the whole diff from its base to
    integration's tip is comment-only too: its record says so, the publish records "comments-only", and it is
    published at once without G7 (after that stamp), with land-verdict pass's exit codes: 3 the publish refused (base
    moved, or a member sent back, withdrawn or reworked after it landed), 1 a publish failure (which leaves the record
    waiting for `land-verdict <change> pass`), or the zone moves after the
    publish failed with a library, value or OS error (the publish stands; they run after the landing lock is released,
    moves_after_lock; any other move error is raised as itself)
    (wait_for_verdict does this last step).

    With no change, or --all, the batch form (SPEC v5.5 §8): every approved squash out (batch_queue) lands in approval
    order, a landing set whole at its latest member's approval. None: one line, exit 0. One: as if it were named, but a
    request squash (`docs:<request>`) by its key, as one member. Two or more, or that one: land_batch lands each in
    turn (a conflicted or refused member does not stop the rest; a refused one, or a landing set with one, waits
    for the next batch) and the landed ones wait for one verdict (wait_for_verdict); exit 0 when any landed, else 2 when any conflicted, else 3. A change and --all together: exit 2. While a landing
    waits for its verdict, the batch form adds the squashes not in it, before its G7 has started (add_to_landed); a
    named change, an add with nothing to add, or an add once its G7 has started is refused, exit 5.

    The change named is resolved once, to its change ID, which names it in the printed lines, and its commit, whose
    zone (zone_at_commit) is the one whose squash out lands. No ZIT lock is held (SPEC v5.5 §8 step 1): G6 reads
    the squash's change ID and resolves it to its commit (zone_squash_commit), then reads the change ID again
    (zone_squash), which must still be the one named (a different one: exit 5); a match holds that commit, as a
    withdrawn change ID is retired and never returns (SPEC v5.5 §7 step 6), and
    the approval check at that commit runs once, at G6, and exactly that commit lands and is recorded; neither waits
    for the zone's squash command. Under the zone's landing-hold lock (land_under_zit_lock) the squash is written into
    LANDING_FILE before its merge and its commit read again: moved since the check, it leaves the record, exit 5. A
    comment-only publish's zone moves run after the
    landing lock is released, before the command returns (moves_after_lock).

    Under the landing lock, before anything else, require_seat lets only the integrator's session, a run with no
    session, and the orchestrator's batch form while a landing waits whose G7 has not started run it; any other is
    refused, exit 5."""
    require_landing(ports, "land-change", team)
    every = getattr(a, "all", False)
    if a.change is not None and every:
        die(ports, "land-change: name a change or --all, not both", CONFLICT)
    what = "land-change" if a.change is None else f"land-change {a.change}"
    with moves_publish.moves_after_lock(ports, team), Lock(ports, team):
        require_seat(ports, team, "land-change", batch=a.change is None)
        if positions_hold(ports, team):
            die(ports, f"{what}: the v55 guard holds landings: integration or base is off its recorded position")
        waiting = team.dir / LANDING_FILE
        if is_file(waiting, ports=ports):
            landing_assemble.add_to_landed(ports, team, what, a.change, json.loads(ports.files.read_text(waiting)))
            return
        change = a.change
        if change is None:
            with jj_failures(ports, what):
                queue = landing_batch.batch_queue(ports, team)
            if not queue:
                ports.emit("nothing to land: no approved squash waits")
                return
            if len(queue) > 1 or next(iter(queue.values())).startswith("docs:"):
                _land_queue(ports, team, queue)
                return
            change = next(iter(queue))
        _land_one(ports, team, change)


def _land_queue(ports: LandingPorts, team: Team, queue: dict[str, str]) -> None:
    """Land the batch ({change_id: zone}, batch_queue's) and leave it waiting (or published, when every member is
    comment-only and so is the whole diff from base to integration's tip); exit 2 or 3 when nothing landed. land_batch
    takes each member's zone from the queue."""
    conflicted = []
    with jj_failures(ports, "land-change"):
        folder, rec = landing_assemble.land_batch(ports, team, list(queue), conflicted, queue)
    if rec is None:
        raise SystemExit(CONFLICT if conflicted else GATE)
    landing_waiting.wait_for_verdict(ports, team, rec.get("change_id"), rec, folder, "land-change")


def _refuse_held(ports: LandingPorts, what: str, hold: dict | None, change_id: str) -> None:
    """A squash held with land-hold is not waiting (SPEC v5.5 §8): refuse it, naming why and how to release it."""
    if hold is not None:
        die(ports, f"{what}: {change_id} is held ({hold.get('because')}): land-hold {change_id} --release")


def _set_queue(ports: LandingPorts, team: Team, what: str, held: dict) -> dict[str, str]:
    """The landing set `held` (landing_set's) as a batch queue, {change_id: zone} in set order, when every member
    zone's squash out is approved at its commit (standing_approval) and none is held; else refused (exit 5), naming
    the member that waits, and nothing lands or is recorded."""
    holds = landing_holds.squash_holds(ports, team)
    waiting = landing_set_unapproved.set_unapproved(ports, team, held)
    queue = {}
    for zone in held["zones"]:
        change_id = landing_integration.zone_squash(ports, team, zone)
        if change_id is None:
            die(ports, f"{what}: zone {zone} has no squash out; set {held['name']} lands whole")
        _refuse_held(ports, what, holds.get(change_id), change_id)
        if zone in waiting:
            die(ports, f"{what}: {change_id} waits for its approval; set {held['name']} lands whole")
        queue[change_id] = zone
    return queue


def _land_one(ports: LandingPorts, team: Team, change: str) -> None:
    """Land one named change and leave it waiting for its verdict, or published when it is comment-only. On a team
    SPEC-tatertot-stage5 §5.4). A change whose zone is in a landing set (landing_set, §17) lands its whole set as one
    batch, in set order (_set_queue, _land_queue), once its zone's squash out (zone_squash) is read again and is
    still that change; a different one refuses it, exit 5, before anything lands. A change in an open feature (§17A)
    never lands alone: its whole landing goes as one batch, producers first, or it is refused (feature_queue)."""
    what = f"land-change {change}"
    with jj_failures(ports, what):
        change_id, commit = ports.history.resolve_revision(team.repo, change)
        _refuse_held(ports, what, landing_holds.squash_holds(ports, team).get(change_id), change_id)
        zone = landing_integration.zone_at_commit(ports, team, commit, what)
        queue = landing_batch.feature_queue(ports, team, what, change_id, zone)
        if queue is None and (held := folders_membership.landing_set(ports, team, zone)) is not None:
            if landing_integration.zone_squash(ports, team, zone) != change_id:
                die(ports, f"{what}: no zone's squash record holds {change_id}")
            queue = _set_queue(ports, team, what, held)
            for member, member_zone in list(queue.items()):
                queue = landing_batch.feature_queue(ports, team, what, member, member_zone) or queue
        if queue is None:
            folder, current, landing = landing_merge.land_under_zit_lock(ports, team, change, change_id, zone)
    if queue is not None:
        _land_queue(ports, team, queue)
        return
    if not landing.landed:
        approval_verify.refuse_conflicted_landing(ports, team, change_id, zone, landing)
    record_positions(ports, team, {f"refs/heads/{team.integration}": landing.position}, "land-change")
    ports.emit(f"landed {change_id} on {team.integration} at {landing.position}")
    if landing.resolved:
        ports.emit(f"union-resolved: {', '.join(landing.resolved)}")
    base = recorded_positions(ports, team.dir / POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
    # §8 step 2 (the change list) runs for every landing, comment-only or not.
    rec = {
        "change_id": change_id,
        "commit": current,
        "zone": zone,
        "position": landing.position,
        "base": base,
        "changed": landing_membership.landing_list(ports, team, folder, base, landing.position),
        "time": now(ports),
    }
    landing_waiting.wait_for_verdict(ports, team, change, rec, folder, "land-change")
