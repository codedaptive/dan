from pathlib import Path

from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.manifest.reader import session_root


def hand_step_folder(ctx) -> Path | None:
    try:
        root = session_root(cached_manifest(ctx))
    except (KeyError, TypeError):
        return None
    if not isinstance(root, str) or not root:
        return None
    home = Path(ctx.expand(root))
    return home / "team" / "hand-steps" if home.is_absolute() else None
