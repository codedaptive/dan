from __future__ import annotations

from dataclasses import replace

from dan.landing.folders.checks import require_tool_check
from dan.landing.folders.rewritten_replay import RewrittenReplay
from dan.landing.shared.commands import GATE, die, out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def replay_rewritten_partners(
    ports: LandingPorts, team: Team, rec: dict, zone_tip: str, status: dict | None, producers: set[str]
) -> RewrittenReplay | None:
    """SPEC v5.5 §17 step 5: under the join lock, the replay still to prove, else None. A pinned replay resumes from
    its saved inputs. A new one needs a producer tip that has left its zone, and is previewed when the rewrite touches
    the request's files. The caller pins it just before the join call."""
    pinned = RewrittenReplay.pinned(rec)
    if pinned and pinned.verify_if_moved(ports, rec):
        return None
    tree = rec["tree"]
    inputs = pinned.inputs if pinned else _producer_tips(status, producers)
    if not inputs:
        return None
    sides = [out(ports, tree, "rev-parse", "--verify", f"refs/heads/zone/{zone}") for zone in inputs]
    replay = replace(pinned, zone_tip=zone_tip, sides=sides) if pinned else RewrittenReplay(
        tree, status.get("base"), out(ports, tree, "rev-parse", "HEAD"), zone_tip, inputs, sides)
    rewrites = [(old, side) for old, side in zip(inputs.values(), sides)
                if not ports.git_history.is_ancestor(tree, old, side)]
    if not rewrites:
        rec.pop(RewrittenReplay.KEY, None)
        return None
    require_tool_check(ports, team, rec)
    if not replay.holds(ports, replay.base, inputs.values()):
        die(ports, f"not-joined {rec['wo']}: Wuji base {replay.base} does not hold the request's producer inputs",
            GATE)
    if _touches_own_paths(ports, replay, rewrites):
        replay.preview(ports, rec)
    return replay


def _producer_tips(status: dict | None, producers: set[str]) -> dict[str, str]:
    return {p["zone"]: p["tip"] for p in (status or {}).get("partners") or ()
            if p.get("zone") in producers and p.get("tip")}


def _touches_own_paths(ports: LandingPorts, replay: RewrittenReplay, rewrites: list[tuple[str, str]]) -> bool:
    own = set(ports.git_history.changed_paths(replay.tree, replay.base, replay.tip))
    return any(own & set(ports.git_history.changed_paths(replay.tree, old, side)) for old, side in rewrites)
