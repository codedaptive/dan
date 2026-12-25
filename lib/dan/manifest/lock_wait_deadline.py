from collections.abc import Mapping

from dan.model.errors import ManifestError


def lock_wait_deadline(m: Mapping) -> float:
    land = m.get("land", {})
    if not isinstance(land, Mapping):
        raise ManifestError(f"manifest key [land] must be a table, not {type(land).__name__}")
    if "lock_wait_deadline_s" not in land:
        return 1800.0
    value = land["lock_wait_deadline_s"]
    if type(value) in (int, float) and value >= 0:
        return float(value)
    raise ManifestError(f"manifest key [land] lock_wait_deadline_s must be a number of seconds >= 0, got {value!r}")
