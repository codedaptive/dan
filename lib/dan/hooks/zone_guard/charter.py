"""The product's charter: the file the team manifest's top-level `charter` key names (ctx.manifest).

The creator sets the key (the orchestrator does not); the start hook shows the file's text again to the orchestrator and the
designer after a compaction (mode_start). Unset means no charter, and the hook prints nothing.
"""
from pathlib import Path

from dan.hooks.zone_guard.manifest_table import manifest_table


def charter(ctx) -> tuple[str, str]:
    """(the path as the manifest writes it, the file's text stripped). ("", "") when the key is unset, not a
    string, empty or blank, or the manifest or the file is missing, unreadable, unparsable, not UTF-8 or
    whitespace-only, or a `~user` path names no such user. Never raises."""
    path = manifest_table(ctx).get("charter")
    if not isinstance(path, str) or not path.strip():
        return "", ""
    try:
        text = ctx.ports.files.read_text(ctx.expanded(Path(path))).strip()
    # OSError: the charter file missing or unreadable; ValueError: not UTF-8; RuntimeError: expanduser on an
    # unknown ~user.
    except (OSError, ValueError, RuntimeError):
        return "", ""
    return (path, text) if text else ("", "")
