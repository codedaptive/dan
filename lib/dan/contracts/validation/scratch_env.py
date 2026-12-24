import os
from pathlib import Path


def scratch_env(root: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("MOOT") and "ESTATE" not in key}
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
                "XDG_CACHE_HOME", "TMPDIR", "CFFIXED_USER_HOME"):
        env[key] = str(root)
    return env
