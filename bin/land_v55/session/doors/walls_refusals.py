from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def walls_refusals(team_file, lanes, lane, paths, manifest=None) -> list[tuple[str, str]]:
    """The (path, owner) pairs among `paths` that `lane` may not change, in order.
    The rule is dan.paths.walls, the one zone-guard.py uses; this keeps no list of owned paths.
    The lane's facts are the ones the launch script gives the guard: its zone path, its owns and
    team/team.json, plus the team manifest's top-level orchestrator_owns (SPEC v5.5 §20), which refused_by gives
    the orchestrator for every lane. Fails closed when lane_walls cannot be imported."""
    try:
        from dan.program.walls import load_walls
        from dan.paths.walls import refused_by
    except Exception as e:
        host.sys.exit(f"push-up refused: lane_walls unavailable at {host.TOOL_DIR / 'share'} ({e}). "
                 "The walls check cannot run, so nothing was pushed.")
    rec = lanes[lane]
    walls = load_walls(lane=lane, zone=rec.get("path", ""), owns=rec.get("owns") or [],
                                  team_json=team_file, codeteam_home=host.TOOL_DIR, manifest=manifest)
    return [(p, owner) for p in paths if (owner := refused_by(p, walls)) is not None]
