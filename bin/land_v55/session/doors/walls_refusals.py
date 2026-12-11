from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def walls_refusals(team_file, lanes, lane, paths, manifest=None) -> list[tuple[str, str]]:
    """The (path, owner) pairs among `paths` that `lane` may not change (ruling R-3), in order.
    The rule is lane_walls.py in share/, the one zone-guard.py uses; this keeps no list of owned paths.
    The lane's facts are the ones the launch script gives the guard: its zone path, its owns and
    team/team.json, plus the team manifest's top-level orchestrator_owns (S-8), which refused_by gives
    the orchestrator for every lane. Fails closed when lane_walls cannot be imported."""
    share = str(host.TOOL_DIR / "share")
    if share not in host.sys.path:
        host.sys.path.append(share)
    try:
        import lane_walls
    except Exception as e:
        host.sys.exit(f"push-up refused: lane_walls unavailable at {share} ({e}). "
                 "The walls check cannot run, so nothing was pushed.")
    rec = lanes[lane]
    walls = lane_walls.load_walls(lane=lane, zone=rec.get("path", ""), owns=rec.get("owns") or [],
                                  team_json=team_file, codeteam_home=host.TOOL_DIR, manifest=manifest)
    return [(p, owner) for p in paths if (owner := lane_walls.refused_by(p, walls)) is not None]
