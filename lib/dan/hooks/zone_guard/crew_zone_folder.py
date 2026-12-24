from pathlib import Path


def crew_zone_folder(ctx, p: str) -> bool:
    if not ctx.state.AGENT_ID or not ctx.TEAM_ROOT or not ctx.LANE:
        return False
    return Path(p).is_relative_to(Path(ctx.ports.files.realpath(ctx.TEAM_ROOT)) / "zwt" / ctx.LANE)
