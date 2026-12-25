import tomllib
from pathlib import Path

from dan.buildq.dependencies import SlotPorts


def read_queue_toml(ports: SlotPorts, path: Path) -> dict:
    return tomllib.loads(ports.files.read_text(path))
