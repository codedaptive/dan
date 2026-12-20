from collections.abc import Iterable

from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.team_repository import team_repository
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind


def diff_folder_strict(ctx, folders: Iterable[str | None]) -> bool:
    workshop = "workshop_files" in manifest_table(ctx)
    for folder in folders:
        if folder is None:
            return True
        root = worktree_root(ctx, folder)
        if root is not None and (wuji_kind(ctx, root) or ("",))[0] == "request":
            return True
        if workshop and team_repository(ctx, folder):
            return True
    return False
