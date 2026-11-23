"""history_mr: whether a team keeps its history with Mortar, the manifest's `[land] history = "mr"`.

Every other value, and no value at all (no key, no [land], a [land] that is not a table), means jj, the default, so a
team that has not chosen Mortar keeps jj's rules. The caller parses the manifest once and passes the mapping.
Stdlib only.
"""
from collections.abc import Mapping


def history_mr(manifest: Mapping) -> bool:
    """True only when `[land] history` of the parsed manifest is "mr"."""
    land = manifest.get("land")
    return isinstance(land, Mapping) and land.get("history") == "mr"
