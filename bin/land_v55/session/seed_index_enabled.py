from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def seed_index_enabled(manifest: str | None) -> bool:
    """The team's `[land] seed_index` switch, read as codeteam-land reads it: the value's truthiness, on when absent.
    With CODETEAM_MANIFEST unset (the caller passes None, or an empty path) the switch reads as on, land's default.
    A manifest that cannot be read or parsed, or a `land` that is not a table, also reads as on."""
    if not manifest:
        return True
    try:
        land = host.tomllib.loads(host.Path(manifest).read_text()).get("land", {})
    except (OSError, ValueError):
        return True
    return not isinstance(land, dict) or bool(land.get("seed_index", True))
