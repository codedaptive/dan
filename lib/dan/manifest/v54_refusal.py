from dan.manifest.landing import uses_v55

_REFUSAL = "v5.4 landing no longer exists; remove v55 = false"


def v54_refusal(manifest) -> str | None:
    land = manifest.get("land")
    if not isinstance(land, dict):
        return None
    if land.get("enabled") is True and not uses_v55(manifest):
        return _REFUSAL
    return None
