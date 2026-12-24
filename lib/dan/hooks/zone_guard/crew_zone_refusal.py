from dan.hooks.words.config import CREW_ROUTE
from dan.hooks.zone_guard.request_root import request_root
from dan.hooks.zone_guard.wuji_request import wuji_request


def crew_zone_refusal(ctx, what: str, cwd: str | None = None) -> str:
    zone = ctx.TEAM_ROOT / "zwt" / ctx.LANE
    reason = f"{CREW_ROUTE}{what} is in the coordinator's zone folder `{zone}`."
    for path in (cwd, *ctx.state.CALL_PATHS):
        if not path:
            continue
        try:
            root = request_root(ctx, ctx.ports.files.realpath(path), str(ctx.TEAM_ROOT), ctx.LANE)
        except ValueError:
            continue
        if root:
            return f"{reason} Write in your request folder `{root}` instead."
    base = ctx.TEAM_ROOT / "wo" / ctx.LANE
    try:
        names = [name for name in ctx.ports.files.list_folder(base) if wuji_request(ctx, base / name)]
    except OSError:
        names = []
    return (f"{reason} Write in your request folder under `{base}` instead."
            + (f" Open request folders: {', '.join(names)}." if names else ""))
