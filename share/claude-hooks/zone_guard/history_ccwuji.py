"""history_ccwuji: whether a team keeps its history with Wuji (ccwuji), the manifest's `[land] history = "ccwuji"`.

Every other value, and no value at all (no key, no [land], a [land] that is not a table), means jj, the default, so a
team that has not chosen ccwuji keeps jj's rules. The caller parses the manifest once and passes the mapping.
Stdlib only.
"""
from collections.abc import Mapping


def history_ccwuji(manifest: Mapping) -> bool:
    """True only when `[land] history` of the parsed manifest is "ccwuji"."""
    land = manifest.get("land")
    return isinstance(land, Mapping) and land.get("history") == "ccwuji"
