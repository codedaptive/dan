from __future__ import annotations

from contextlib import ExitStack, nullcontext
from functools import partial

import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.keep_squash import keep_squash
from dan.landing.approval.settle_failed_withdraw import settle_failed_withdraw
from dan.landing.approval.tell_withdrawn import tell_withdrawn
from dan.landing.approval.withdraw_docs_request import withdraw_docs_request
from dan.landing.approval.withdraw_waiting import refuse_waiting
from dan.landing.documents.docs_request import docs_request
from dan.landing.documents.squash import request_squash_ref
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.zones import existing_zone_folder
from dan.landing.review.fixes import drop_fixes
from dan.landing.shared.commands import CONFLICT, GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_squash_withdraw(ports: LandingPorts, team: Team, a: object) -> None:
    require_v55(ports, "squash-withdraw", team)
    step = f"squash-withdraw {a.zone}"
    if not a.reason.strip():
        die(ports, f"{step}: --reason must give the reason", CONFLICT)
    if a.zone.startswith("docs:"):
        with jj_failures(ports, step):
            squash = request_squash_ref(ports, team, a.zone)
            if squash is None:
                die(ports, f"{step}: {a.zone} has no squash out")
            if not docs_request(ports, team, a.zone):
                die(ports, f"{step}: {a.zone} is not a docs cut")
            _, commit, change_id = squash
            approved = withdraw_docs_request(
                ports, team, a.zone.removeprefix("docs:"), change_id, commit, a.reason, step=step
            )
    else:
        folder = existing_zone_folder(ports, team, "squash-withdraw", a.zone)
        change_id, made, approved = _withdraw_under_zit_lock(ports, team, a, folder, team.m.get("base", "main"))
        commit = made.commit_id
    tell_withdrawn(team, a.zone, change_id, commit, a.reason, approved)
    ports.emit(f"withdrew {change_id} {commit}; kept as refs/archive/squash/{change_id}")


def _withdraw_under_zit_lock(ports: LandingPorts, team, a, folder, origin):
    """Under the zone's ZIT lock, taken without waiting, so squash commands on the zone stay apart. It takes no landing
    lock (SPEC v5.5 §8 step 1) and waits at most for G8's approvals window, from G8's second review read until base
    has moved. A squash already on integration is refused from a plain read of the landing record (waiting_landing,
    §7 step 6).
    codeteam_jj.withdraw hands its keep the squash's commit before any write. keep, in one hold of the approvals lock,
    refuses (exit 5) a commit already on base (commit_on_base) or records the withdrawal, then releases the lock and
    archives the commit. No library call runs under that lock, and G8 holds it from its second read until base has
    moved, so a withdraw recorded before that read takes the member out of its batch and one after it finds the squash
    on base. When anything escapes codeteam_jj.withdraw once the record is saved, settle_failed_withdraw reads the
    squash out again (outside the approvals lock): still out, the record is removed under the approvals lock and the
    failure stands; retired, the record stays, its review is closed, its fixes entry carried and Kong (and Nagatha
    when approved) told (exit 1); unreadable, the record, its review and its fixes entry stay and nobody is told
    (exit 1). After codeteam_jj.withdraw returns: close its review (drop_squash_review, which takes the approvals lock
    itself; the flock is not re-entrant) and carry its fixes entry to the zone's next squash (drop_fixes) instead of
    dropping it, since its work stays on the zone.
    Returns its change ID, codeteam_jj.withdraw's Squash and the commit the zone's approval named before (or None)."""
    step = f"squash-withdraw {a.zone}"
    key = f"zone/{a.zone}"
    with jj_failures(ports, step), ExitStack() as held:
        try:
            held.enter_context(
                ports.history.zit_lock(team.repo, key, lock=partial(moves_locks.file_lock, ports, wait=False))
            )
        except BlockingIOError:
            die(
                ports,
                f"{step}: {key} holds its ZIT lock (zone tests, a join or a squash running); "
                "withdraw again later",
                GATE,
            )
        change_id = ports.history.squash_out(team.repo, folder, origin, key)
        if change_id is None:
            die(
                ports,
                f"{step}: {key} has no squash out: none is recorded, or it is gone or published "
                "(a published squash is never withdrawn)",
            )
        refuse_waiting(ports, team, change_id, step)
        approved, saved = None, None

        def keep(commit):
            def on_saved(previous):
                nonlocal approved, saved
                approved, saved = previous, commit

            keep_squash(
                ports, team, a.zone, change_id, commit, a.reason, step=step, on_saved=on_saved
            )

        try:
            made = ports.history.withdraw(team.repo, folder, origin, key, lock=lambda path: nullcontext(), keep=keep)
        except BaseException as e:
            if saved is not None:
                settle_failed_withdraw(
                    ports,
                    team,
                    a.zone,
                    change_id,
                    saved,
                    a.reason,
                    approved,
                    e,
                    lambda: ports.history.squash_out(team.repo, folder, origin, key),
                    step=step,
                )
            raise
        approval_storage.drop_squash_review(ports, team, a.zone, made.commit_id, change_id)
        try:
            drop_fixes(ports, team, change_id, a.zone)
        except (OSError, ValueError) as e:
            ports.emit(
                f"{step}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next squash: {e}",
                file=ports.stderr(),
            )
        return change_id, made, approved
