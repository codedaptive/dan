import json

from dan.hooks.session import Session


def seat_key(ctx: Session) -> str:
    try:
        team = json.loads(ctx.ports.files.read_text(ctx.TEAM_ROOT / "team" / "team.json"))
    except (OSError, ValueError, RecursionError):
        return ctx.LANE
    lanes = team.get("lanes") if isinstance(team, dict) else None
    if not isinstance(lanes, dict) or ctx.LANE in lanes:
        return ctx.LANE
    for key in lanes:
        if f"Coord-{key}".casefold() == ctx.LANE.casefold():
            return key
    return ctx.LANE
