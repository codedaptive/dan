import os

from dan.hooks.zone_guard.cd_folder import cd_folder
from dan.hooks.zone_guard.unknown_base import unknown_base


def prefix_folder(ctx, d: str | None, cwd: str | None, prefix: list[str]) -> str | None:
    if d is None or "$" in d or "`" in d:
        return cwd if d is None else None
    folder = cd_folder(ctx, d, cwd or ctx.SWT, cwd, "noglob" not in map(os.path.basename, prefix))
    return None if unknown_base(ctx, d, cwd) else folder
