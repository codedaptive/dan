from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.paths.env_name import env_name


def queue_conf(ports: SlotPorts, q: Path) -> Path:
    return ports.cwd / ports.expand(ports.env.get(env_name("CODETEAM_QUEUE_CONF")) or q.parent / "queue.toml")
