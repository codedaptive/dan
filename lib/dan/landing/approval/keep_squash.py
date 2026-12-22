from collections.abc import Callable

import dan.landing.approval.accept as approval_accept
import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.landing.shared.commands import die, git, now
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_squash(
    ports: LandingPorts,
    team: Team,
    zone: str,
    change_id: str,
    commit: str,
    reason: str,
    *,
    step: str,
    on_saved: Callable[[str | None], None] | None = None,
) -> str | None:
    ref = f"refs/archive/squash/{change_id}"
    with moves_locks.approvals_lock(ports, team):
        if approval_accept.commit_on_base(ports, team, commit, step):
            die(
                ports,
                f"{step}: {change_id} at {commit} is published to {team.m.get('base', 'main')}; "
                "a published squash is never withdrawn",
            )
        approved = approval_storage.approved_commit(ports, team, zone, commit)
        approval_storage.save_withdrawal(
            ports,
            team,
            {
                "change_id": change_id,
                "commit_id": commit,
                "zone": zone,
                "reason": reason,
                "time": now(ports),
                "ref": ref,
                "approved": approved,
            },
        )
        if on_saved is not None:
            on_saved(approved)
    r = git(ports, team.repo, "update-ref", ref, commit, check=False)
    if r.returncode != 0:
        die(
            ports,
            f"{step}: could not keep {commit} as {ref}: {r.stderr.strip()}; nothing is "
            f"withdrawn: {change_id} is still out and its review stands; withdraw again",
            1,
        )
    return approved
