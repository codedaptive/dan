import errno
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.runner.read_queue_toml import read_queue_toml
from dan.buildq.runner.say import say
from dan.paths.env_name import env_name
from dan.paths.queue_conf_path import queue_conf_path


def _patterns(path: Path, table: dict, key: str) -> tuple[str, ...]:
    values = table.get(key, [])
    if not isinstance(values, list):
        say(f"buildq: {path!r} job_env.{key} not read, it must be a list: {values!r}")
        return ()
    patterns = []
    for value in values:
        if isinstance(value, str) and (pattern := value.strip()):
            patterns.append(pattern)
        else:
            say(f"buildq: {path!r} dropped invalid job_env.{key} entry {value!r}")
    return tuple(patterns)


def job_env_patterns(ports: SlotPorts, q: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    path = queue_conf_path(ports.env, ports.cwd, q.parent / "queue.toml", ports.expand)
    try:
        table = read_queue_toml(ports, path).get("job_env", {})
        if not isinstance(table, dict):
            raise ValueError("job_env must be a table")
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno == errno.ENOENT and not ports.env.get(env_name("CODETEAM_QUEUE_CONF")):
            return (), ()
        say(f"buildq: {path!r} not read, job_env patterns from queue.toml not applied: {error!r}")
        return (), ()
    return _patterns(path, table, "drop_affixes"), _patterns(path, table, "drop_parts")
