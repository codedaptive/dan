# the ownership rule, shared with push-up


def lane_rule(ctx):
    """The lane's ownership facts (lane_walls.Walls), built on first use, never at import. Its owns
    are team.json's for the lane (it follows the manifest, refreshed at promote), else CODETEAM_OWNS."""
    if ctx.state._WALLS is None:
        team_json = ctx.TEAM_ROOT / "team" / "team.json" if ctx.TEAM_ROOT else None
        ctx.state._WALLS = ctx.load_walls(lane=ctx.LANE, zone=ctx.ZONE, owns=ctx.lane_own_owns(team_json, ctx.LANE, ctx.ENV_OWNS),
                                  team_json=team_json, codeteam_home=ctx.CT_HOME, manifest=ctx.manifest)
    return ctx.state._WALLS
