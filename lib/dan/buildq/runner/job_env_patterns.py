import errno
import tomllib
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.runner.queue_conf import queue_conf
from dan.buildq.runner.say import say
from dan.paths.env_name import env_name


def _patterns(table: dict, key: str) -> tuple[str, ...]:
    values = table.get(key, [])
    if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
        raise ValueError(f"job_env.{key} must be a list of nonblank strings")
    return tuple(values)


def job_env_patterns(ports: SlotPorts, q: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    path = queue_conf(ports, q)
    try:
        table = tomllib.loads(ports.files.read_text(path)).get("job_env", {})
        if not isinstance(table, dict):
            raise ValueError("job_env must be a table")
        return _patterns(table, "drop_affixes"), _patterns(table, "drop_parts")
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno == errno.ENOENT and env_name("CODETEAM_QUEUE_CONF") not in ports.env:
            return (), ()
        say(f"buildq: {path!r} not read, job_env patterns from queue.toml not applied: {error!r}")
        return (), ()
