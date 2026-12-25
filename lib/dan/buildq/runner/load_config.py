from pathlib import Path

from dan.buildq.runner.queue_toml import queue_toml
from dan.buildq.runner.table_config import table_config
from dan.model.queue import Config


def load_config(ports, path: Path) -> Config:
    return table_config(ports, queue_toml(ports, path))
