from __future__ import annotations

from contextlib import nullcontext

from dan.landing.folders.rewritten_replay import RewrittenReplay
from dan.landing.shared.commands import GATE, die
from dan.model.history import JoinResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def join_and_record_base(
    ports: LandingPorts, team: Team, rec: dict, consumer: bool, rebase_first: bool, missing_base: str | None
) -> tuple[JoinResult, str | None]:
    """Run the join call under the ZIT lock the caller holds, and record the Wuji base of a consumer with no pinned
    replay. A moved answer with no base is refused with missing_base when the caller gives one."""
    try:
        answer = ports.history.join(team.repo, rec["tree"], "@-", rec["bookmark"], lock=lambda _path: nullcontext(),
                                    **ports.join_base(rec.get("base")))
    finally:
        base = ports.wuji_base(rec["tree"]) if consumer else None
        if base and RewrittenReplay.KEY not in rec:
            rec["base"] = base
            if not rebase_first:
                rec["zone_boundary"] = base
    if missing_base and answer.status == "moved" and not base:
        die(ports, missing_base, GATE)
    return answer, base
