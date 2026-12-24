from pathlib import Path


def machine_toml() -> Path:
    return Path.home() / ".codeteam" / "machine.toml"
