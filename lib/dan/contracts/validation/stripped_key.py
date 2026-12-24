from .scratch_home_keys import SCRATCH_HOME_KEYS


def stripped_key(key: str) -> bool:
    return key.startswith("MOOT") or "ESTATE" in key or (
        key.startswith("XDG_") and key not in SCRATCH_HOME_KEYS
    )
