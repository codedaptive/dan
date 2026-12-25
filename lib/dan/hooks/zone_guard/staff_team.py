from pathlib import Path

from dan.hooks.zone_guard.manifest_landing_root import manifest_landing_root
from dan.hooks.zone_guard.manifest_table import cached_manifest


def staff_team(ctx) -> Path | None:
    """The team root the manifest names (worktree_root, or the landing root from the manifest's name), resolved; None
    when it names none or cannot be read."""
    try:
        manifest = cached_manifest(ctx)
        if "worktree_root" not in manifest and not manifest.get("product"):
            return None
        root = manifest_landing_root(ctx, manifest)
        if not isinstance(root, str):
            return None
        return ctx.resolved(ctx.expanded(root))
    except (OSError, ValueError, RuntimeError):
        return None
