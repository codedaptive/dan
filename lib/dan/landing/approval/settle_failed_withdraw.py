from collections.abc import Callable

import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.tell_withdrawn import tell_withdrawn
from dan.landing.review.fixes import drop_fixes
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def settle_failed_withdraw(
    ports: LandingPorts,
    team: Team,
    zone: str,
    change_id: str,
    commit: str,
    reason: str,
    approved: str | None,
    error: BaseException,
    read_squash_out: Callable[[], str | None],
    *,
    step: str,
) -> None:
    """After a failure once the withdrawal is recorded, with the ZIT lock still held. The
    squash still out: remove the record under the approvals lock and return, so the caller re-raises the failure. Its change
    ID retired: keep the record, close its review (drop_squash_review takes the approvals lock itself), carry its
    fixes entry to the zone's next squash (drop_fixes), tell Kong and Nagatha as a withdraw that succeeds does
    (tell_withdrawn) and exit 1. Whether it is out cannot be read: keep the record, so G8 never publishes the change,
    leave its review and fixes entry, tell nobody, and exit 1; a rerun overwrites the record only while the squash is
    still out (a retired one answers exit 5)."""
    failure = error.code if isinstance(error, SystemExit) else error
    try:
        out = read_squash_out()
    except Exception as read_error:
        die(
            ports,
            f"{step}: {change_id} is recorded as withdrawn, but a later step failed: {failure}; and "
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
            f"{step}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next "
            f"squash: {e}",
            file=ports.stderr(),
        )
    tell_withdrawn(team, zone, change_id, commit, reason, approved)
    die(
        ports,
        f"{step}: {change_id} is withdrawn (its change ID is retired) and recorded, but a later "
        f"step failed: {failure}; its review is closed",
        1,
    )
