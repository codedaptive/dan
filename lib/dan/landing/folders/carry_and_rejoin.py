from __future__ import annotations

import sys
from collections.abc import Callable
from functools import partial

from dan.landing.checks.proof import request_gate
from dan.landing.folders.checks import carry_tool_check
from dan.landing.folders.rewritten_replay import RewrittenReplay
from dan.model.errors import GitError
from dan.model.history import JoinResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def carry_and_rejoin(
    ports: LandingPorts, team: Team, rec: dict, row: dict | None, replay: RewrittenReplay | None, current: bool,
    moved: JoinResult, join: Callable[[], JoinResult],
) -> tuple[JoinResult, bool]:
    """Carry the receipt over a moved request folder and join again, under the ZIT lock the caller holds. The answer is
    the newest join result and whether it stands; False means the receipt is not carried. replay is the verified
    rewritten-producer replay, else None: it widens the reach check, and its receipt does not cover a second move."""
    reach = None if replay is None else partial(_replay_reach, ports, replay, rec["base"])
    if not carry_tool_check(ports, team, rec, row, reach):
        return moved, False
    if current:
        request_gate(ports, team, rec, rec["base"])
        team.save_wo(rec)
    result = join()
    if replay is None or result.status != "moved" or result.conflicts:
        return result, True
    team.save_wo(rec)
    print(f"join {rec['wo']}: tool-check not carried: the request moved again after the replay", file=sys.stderr)
    return result, False


def _replay_reach(ports: LandingPorts, replay: RewrittenReplay, base: str) -> set[str]:
    """Every path the replay changed under the request: each pinned producer's old tip to its new one, and the replay's
    old base to the verified base. Tree diffs, so a change the new producer reverted still counts."""
    moves = [*zip(replay.inputs.values(), replay.sides), (replay.base, base)]
    try:
        return {path for old, new in moves for path in ports.git_history.changed_paths(replay.tree, old, new)}
    except GitError as error:
        raise RuntimeError(f"cannot read the replay's moved paths: {error}") from error
