from contextlib import ExitStack, nullcontext
from functools import partial

import dan.landing.approval.storage as approval_storage
import dan.landing.moves.locks as moves_locks
from dan.landing.approval.keep_squash import keep_squash
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def clear_void_squash_ref(ports: LandingPorts, team: Team, zone: str, landed_commit: str, step: str) -> None:
    name = zone.removeprefix("zone/")
    ref = f"refs/wuji/squash/{name}"
    try:
        repo = str(team.repo)
        commit = ports.git_history.refs(repo, (ref,)).get(ref)
        if not commit or commit == landed_commit:
            return
        change = ports.git_history.trailer(repo, commit, "Wuji-Change-Id")
        if not change or not any(row.get("change_id") == change for row in published_rows(ports, team)):
            return
        if change in approval_storage.waiting_landing(ports, team):
            return

        def keep(current):
            if current != commit:
                raise ValueError(f"ref moved from {commit} to {current}")
            keep_squash(ports, team, name, change, commit, reason=f"void rework of {change}, published", step=step)

        key = f"zone/{name}"
        with ExitStack() as held:
            try:
                held.enter_context(
                    ports.history.zit_lock(team.repo, key, lock=partial(moves_locks.file_lock, ports, wait=False))
                )
            except BlockingIOError:
                ports.emit(
                    f"{step}: {key} holds its ZIT lock; void rework {change} at {commit} left at {ref}",
                    file=ports.stderr(),
                )
                return
            ports.history.withdraw(
                team.repo, None, team.m.get("base", "main"), key, lock=lambda path: nullcontext(), keep=keep
            )
            approval_storage.drop_squash_review(ports, team, name, commit, change)
        ports.output(
            f"{step}: withdrew void rework {change} at {commit} from {ref}; kept as refs/archive/squash/{change}"
        )
    except (Exception, SystemExit) as error:
        ports.emit(f"{step}: could not clear void rework at {ref}: {error}", file=ports.stderr())
