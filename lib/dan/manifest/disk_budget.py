from collections.abc import Mapping

from dan.model.errors import ManifestError


def disk_budget_gb(m: Mapping) -> float | None:
    disk = m.get("disk", {})
    if not isinstance(disk, Mapping):
        raise ManifestError(f"manifest key [disk] must be a table, not {type(disk).__name__}")
    if "budget_gb" not in disk:
        return None
    value = disk["budget_gb"]
    if type(value) in (int, float) and value > 0:
        return float(value)
    raise ManifestError(f"manifest key [disk] budget_gb must be a positive number, got {value!r}")
