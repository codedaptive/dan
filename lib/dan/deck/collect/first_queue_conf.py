from functools import partial
from pathlib import Path

from dan.paths.queue_conf_path import queue_conf_path

from ..expand_user import expand_user


def first_queue_conf(ports, queue_conf, folder) -> Path:
    if queue_conf:
        return ports.cwd / expand_user(ports.files, queue_conf)
    return queue_conf_path(ports.environ, ports.cwd, folder.parent / "queue.toml", partial(expand_user, ports.files))
