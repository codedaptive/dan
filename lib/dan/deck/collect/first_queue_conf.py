from pathlib import Path

from dan.paths.queue_conf_path import queue_conf_path


def first_queue_conf(ports, queue_conf, folder) -> Path:
    if queue_conf:
        return ports.expand(Path(queue_conf))
    return queue_conf_path(ports.environ, ports.cwd, folder.parent / "queue.toml", ports.expand)
