from __future__ import annotations

from contextlib import ExitStack, nullcontext
from functools import partial

import dan.landing.approval.accept as approval_accept
import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.folders.zones import existing_zone_folder
from dan.landing.moves.change_lock import change_lock
from dan.landing.review.fixes import drop_fixes
from dan.landing.shared.commands import CONFLICT, GATE, die, git, now
from dan.ports.landing import LandingPorts


def cmd_squash_withdraw(ports: LandingPorts, team, a):
    """Take the zone's squash out of review (codeteam_jj.withdraw), retiring its change ID while its work stays on the
    zone, keeping the squash's last commit as refs/archive/squash/<change ID>, recording the withdrawal with its reason,
    closing its review and carrying its fixes entry to the zone's next squash; tells Kong, and Nagatha when it was
    approved. Exit 0 done, 1 a library refusal, the squash's commit could not
    be kept, or git could not tell whether that commit is on base (then nothing is withdrawn), or a step failed after
    the change ID was retired or while it could not be read whether it was (then the withdrawal stays recorded), 2 a
    blank --reason, 3 the zone's ZIT lock or change lock held,
    5 no squash out, it waits on integration for its verdict, or it was published to base while the withdraw
    waited for G8's approvals window."""
    require_landing(ports, "squash-withdraw", team)
    if not a.reason.strip():
        die(ports, f"squash-withdraw {a.zone}: --reason must give the reason", CONFLICT)
    folder = existing_zone_folder(ports, team, "squash-withdraw", a.zone)
    origin = team.m.get("base", "main")
    change_id, made, approved = _withdraw_under_zit_lock(ports, team, a, folder, origin)
    _tell_withdrawn(team, a.zone, change_id, made.commit_id, a.reason, approved)
    ports.emit(f"withdrew {change_id} {made.commit_id}; kept as refs/archive/squash/{change_id}")


def _withdraw_under_zit_lock(ports: LandingPorts, team, a, folder, origin):
    """Under the zone's ZIT lock and, inside it, its change lock, each taken without waiting, so squash commands and
    joins on the zone stay apart. It takes no landing lock (SPEC v5.5 §8 step 1) and waits at most for
    G8's approvals window, from G8's second review read until base
    has moved. A squash already on integration is refused from a plain read of the landing record (waiting_landing,
    §7 step 6).
    codeteam_jj.withdraw hands its keep the squash's commit before any write. keep, in one hold of the approvals lock,
    refuses (exit 5) a commit already on base (commit_on_base) or records the withdrawal, then releases the lock and
    archives the commit. No library call runs under that lock, and G8 holds it from its second read until base has
    moved, so a withdraw recorded before that read takes the member out of its batch and one after it finds the squash
    on base. When anything escapes codeteam_jj.withdraw once the record is saved, _settle_failed_withdraw reads the
    squash out again (outside the approvals lock): still out, the record is removed under the approvals lock and the
    failure stands; retired, the record stays, its review is closed, its fixes entry carried and Kong (and Nagatha
    when approved) told (exit 1); unreadable, the record, its review and its fixes entry stay and nobody is told
    (exit 1). After codeteam_jj.withdraw returns: close its review (drop_squash_review, which takes the approvals lock
    itself; the flock is not re-entrant) and carry its fixes entry to the zone's next squash (drop_fixes) instead of
    dropping it, since its work stays on the zone.
    Returns its change ID, codeteam_jj.withdraw's Squash and the commit the zone's approval named before (or None)."""
    key = f"zone/{a.zone}"
    with jj_failures(ports, f"squash-withdraw {a.zone}"), ExitStack() as held:
        try:
            held.enter_context(
                ports.history.zit_lock(team.repo, key, lock=partial(moves_locks.file_lock, ports, wait=False))
            )
            held.enter_context(change_lock(ports, team, a.zone, wait=False))
        except BlockingIOError:
            die(
                ports,
                f"squash-withdraw {a.zone}: {key} is busy (zone tests, a join or a squash running); "
                "withdraw again later",
                GATE,
            )
        change_id = ports.history.squash_out(team.repo, folder, origin, key)
        if change_id is None:
            die(
                ports,
                f"squash-withdraw {a.zone}: {key} has no squash out: none is recorded, or it is gone or published "
                "(a published squash is never withdrawn)",
            )
        if change_id in approval_storage.waiting_landing(ports, team):
            die(
                ports,
                f"squash-withdraw {a.zone}: {change_id} is on integration waiting for its verdict: land-verdict "
                f"{change_id} pass|fail first",
            )
        ref = f"refs/archive/squash/{change_id}"
        approved, saved = None, None

        def keep(commit):
            nonlocal approved, saved
            with moves_locks.approvals_lock(ports, team):
                if approval_accept.commit_on_base(ports, team, commit, f"squash-withdraw {a.zone}"):
                    die(
                        ports,
                        f"squash-withdraw {a.zone}: {change_id} at {commit} is published to {origin}; a published "
                        "squash is never withdrawn",
                    )
                approved = approval_storage.approved_commit(ports, team, a.zone, commit)
                approval_storage.save_withdrawal(
                    ports,
                    team,
                    {
                        "change_id": change_id,
                        "commit_id": commit,
                        "zone": a.zone,
                        "reason": a.reason,
                        "time": now(ports),
                        "ref": ref,
                        "approved": approved,
                    },
                )
                saved = commit
            # The ref keeps the archived commit (the squash's pre-withdraw commit) reachable once its change ID is
            # retired. Written before any library write: a failure here finds the squash still out, so the record is
            # removed and its review stands for a rerun.
            r = git(ports, team.repo, "update-ref", ref, commit, check=False)
            if r.returncode != 0:
                die(
                    ports,
                    f"squash-withdraw {a.zone}: could not keep {commit} as {ref}: {r.stderr.strip()}; nothing is "
                    f"withdrawn: {change_id} is still out and its review stands; withdraw again",
                    1,
                )

        # The ZIT lock is held here and its flock is not re-entrant, so the withdraw is told not to take it again.
        try:
            made = ports.history.withdraw(team.repo, folder, origin, key, lock=lambda path: nullcontext(), keep=keep)
        except BaseException as e:
            if saved is not None:
                _settle_failed_withdraw(
                    ports,
                    team,
                    a.zone,
                    change_id,
                    saved,
                    a.reason,
                    approved,
                    e,
                    lambda: ports.history.squash_out(team.repo, folder, origin, key),
                )
            raise
        approval_storage.drop_squash_review(ports, team, a.zone, made.commit_id, change_id)
        # Caught here: jj_failures would turn a ValueError into exit 1, saying the withdraw that happened failed.
        try:
            drop_fixes(ports, team, change_id, a.zone)
        except (OSError, ValueError) as e:
            ports.emit(
                f"squash-withdraw {a.zone}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next squash: {e}",
                file=ports.stderr(),
            )
        return change_id, made, approved


def _tell_withdrawn(team, zone, change_id, commit, reason, approved):
    """The NOTEs a withdraw sends (SPEC v5.5 §7 step 6): Kong with the change ID, zone, commit and reason, and Nagatha
    too when the squash was approved (approved names the approved commit)."""
    team.notify(
        team.c("kong", team.m.get("guard", "Kong")),
        "NOTE",
        f"{change_id} (zone {zone}) withdrawn at {commit}: {reason}. Its review is closed; the "
        "zone's next squash is a new change",
    )
    if approved is not None:
        team.notify(
            team.c("nagatha", "Nagatha"),
            "NOTE",
            f"{change_id} (zone {zone}) withdrawn: {reason}. It was approved at {approved}; it is not landed",
        )


def _settle_failed_withdraw(
    ports: LandingPorts, team, zone, change_id, commit, reason, approved, error, read_squash_out
):
    """After a failure escaping codeteam_jj.withdraw once the withdrawal is recorded, with the ZIT lock still held. The
    squash still out: remove the record under the approvals lock and return, so the caller re-raises the failure. Its change
    ID retired: keep the record, close its review (drop_squash_review takes the approvals lock itself), carry its
    fixes entry to the zone's next squash (drop_fixes), tell Kong and Nagatha as a withdraw that succeeds does
    (_tell_withdrawn) and exit 1. Whether it is out cannot be read: keep the record, so G8 never publishes the change,
    leave its review and fixes entry, tell nobody, and exit 1; a rerun overwrites the record only while the squash is
    still out (a retired one answers exit 5)."""
    step = error.code if isinstance(error, SystemExit) else error
    try:
        out = read_squash_out()
    except Exception as read_error:
        die(
            ports,
            f"squash-withdraw {zone}: {change_id} is recorded as withdrawn, but a later step failed: {step}; and "
            f"whether its change ID is retired cannot be read: {read_error}; its review stands; read the zone's "
            "squash out before withdrawing again",
            1,
        )
    if out == change_id:
        with moves_locks.approvals_lock(ports, team):
            ports.files.remove(team.dir / "withdrawn" / f"{change_id}.json", missing_ok=True)
        return
    approval_storage.drop_squash_review(ports, team, zone, commit, change_id)
    try:
        drop_fixes(ports, team, change_id, zone)
    except (OSError, ValueError) as e:
        ports.emit(
            f"squash-withdraw {zone}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next "
            f"squash: {e}",
            file=ports.stderr(),
        )
    _tell_withdrawn(team, zone, change_id, commit, reason, approved)
    die(
        ports,
        f"squash-withdraw {zone}: {change_id} is withdrawn (its change ID is retired) and recorded, but a later "
        f"step failed: {step}; its review is closed",
        1,
    )
