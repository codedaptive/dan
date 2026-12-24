import os
from pathlib import Path

from .scratch_home import scratch_home
from .scratch_home_keys import SCRATCH_HOME_KEYS
from .stripped_key import stripped_key


def scratch_env(root: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not stripped_key(key)}
    env.update(dict.fromkeys(SCRATCH_HOME_KEYS, str(scratch_home(root))))
    return env
