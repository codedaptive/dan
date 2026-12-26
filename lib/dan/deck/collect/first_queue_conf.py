from pathlib import Path

from dan.paths.queue_conf_path import queue_conf_path


def first_queue_conf(ports, queue_conf, folder) -> Path:
    def expand(path):
        return ports.files.expanduser(str(path))

    if queue_conf:
        return ports.cwd / expand(queue_conf)
    return queue_conf_path(ports.environ, ports.cwd, folder.parent / "queue.toml", expand)
