import errno
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.runner.queue_conf import queue_conf
from dan.buildq.runner.read_queue_toml import read_queue_toml
from dan.buildq.runner.say import say
from dan.paths.env_name import env_name


def _patterns(path: Path, key: str, values: list) -> tuple[str, ...]:
    patterns = []
    for value in values:
        if isinstance(value, str) and (pattern := value.strip()):
            patterns.append(pattern)
        else:
            say(f"buildq: {path!r} dropped invalid job_env.{key} entry {value!r}")
    return tuple(patterns)


def job_env_patterns(ports: SlotPorts, q: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    path = queue_conf(ports, q)
    try:
        table = read_queue_toml(ports, path).get("job_env", {})
        if not isinstance(table, dict):
            raise ValueError("job_env must be a table")
        affixes = table.get("drop_affixes", [])
        parts = table.get("drop_parts", [])
        if not isinstance(affixes, list) or not isinstance(parts, list):
            raise ValueError("job_env.drop_affixes and job_env.drop_parts must be lists")
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno == errno.ENOENT and not ports.env.get(env_name("CODETEAM_QUEUE_CONF")):
            return (), ()
        say(f"buildq: {path!r} not read, job_env patterns from queue.toml not applied: {error!r}")
        return (), ()
    return _patterns(path, "drop_affixes", affixes), _patterns(path, "drop_parts", parts)
