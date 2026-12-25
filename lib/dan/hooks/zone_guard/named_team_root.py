from pathlib import Path

from dan.hooks.zone_guard.manifest_landing_root import manifest_landing_root
from dan.hooks.zone_guard.manifest_table import cached_manifest


def named_team_root(ctx) -> Path | None:
    """The team root the manifest names (worktree_root, or the landing root from the manifest's name), with ~ expanded
    but not resolved, so it may be relative; None when it names none or cannot be read."""
    try:
        manifest = cached_manifest(ctx)
        if "worktree_root" not in manifest and not manifest.get("product"):
            return None
        root = manifest_landing_root(ctx, manifest)
        return ctx.expanded(root) if isinstance(root, str) else None
    except (OSError, ValueError, RuntimeError):
        return None
