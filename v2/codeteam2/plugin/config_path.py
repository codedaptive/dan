import os
from pathlib import Path


def config_path():
    d = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    return Path(d).expanduser() / "teams.toml" if d else Path.home() / ".config" / "codeteam2" / "teams.toml"
