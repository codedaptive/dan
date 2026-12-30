from __future__ import annotations

from collections.abc import Callable

from dan.landing.folders.rewritten_replay import RewrittenReplay
from dan.landing.shared.commands import GATE, die, out
from dan.model.errors import JjError
from dan.model.history import JoinResult, Refusal
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def join_rewritten_replay(
    ports: LandingPorts, team: Team, rec: dict, replay: RewrittenReplay | None, bookmark: str,
    operation: Callable[[], tuple[JoinResult, str | None]],
) -> JoinResult:
    """SPEC v5.5 §17 step 5: run the join call with the pending replay's inputs pinned, and prove the replay before
    a moved answer counts. A joined answer to an unproved replay breaks ccwuji's contract and is refused. A refusal
    that moved nothing releases only a pin made here."""
    if replay is None:
        return operation()[0]
    created = RewrittenReplay.KEY not in rec
    replay.pin(rec)
    team.save_wo(rec)
    try:
        answer, base = operation()
    except JjError as error:
        if created and (error.answer or {}).get("outcome") in (Refusal.REFUSED, Refusal.BUSY):
            _release_unmoved(ports, team, rec, replay, bookmark)
        raise
    if answer.status == "joined":
        die(ports, f"not-joined {rec['wo']}: ccwuji answered joined before the replay was proved, against its "
                   f"contract; the zone ref may already hold the unproved own commits (zone/{rec['zone']}, not "
                   "reverted); pinned inputs kept; take it to the coordinator", GATE)
    if answer.status == "moved" and not answer.conflicts:
        replay.verify(ports, rec, base)
    elif created and answer.status == "not-joined" and answer.outcome in ("not-joined", Refusal.REFUSED, Refusal.BUSY):
        _release_unmoved(ports, team, rec, replay, bookmark)
    return answer


def _release_unmoved(ports: LandingPorts, team: Team, rec: dict, replay: RewrittenReplay, bookmark: str) -> None:
    """Drop the pin when the request is not paused and its base, HEAD and zone ref are the pinned ones."""
    try:
        status = ports.history.wuji.status(replay.tree)
    except JjError:
        return
    if status.get("outcome") == "paused" or status.get("base") != replay.base:
        return
    if out(ports, replay.tree, "rev-parse", "HEAD", bookmark).split() == [replay.tip, replay.zone_tip]:
        del rec[RewrittenReplay.KEY]
        team.save_wo(rec)
