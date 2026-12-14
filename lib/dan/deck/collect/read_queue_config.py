"""read_queue_config: queue.toml's retention and class limits, with zone's defaults."""
import tomllib
from pathlib import Path

from ._conf_num import _conf_num

# Each class's (guaranteed, ceiling) when queue.toml says nothing: the defaults of zone/docs/INTERFACE.md
# "queue.toml", copied from SHARES in bin/codeteam-buildq. A ceiling of 0 means none.
CLASS_SHARES = {"full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}
RETENTION_HOURS = 24


def _table(data, name):
    """data[name] when it is a table, else {} (a value of the wrong type says nothing)."""
    table = data.get(name)
    return table if isinstance(table, dict) else {}


def read_queue_config(ports, path):
    """What the deck uses of queue.toml, each key read as the runner's load_config reads it with the same defaults
    (a file that is missing, unreadable or not TOML, or a value of the wrong type, gives that key its default):
    retention_hours, and each class's guaranteed and ceiling counts from its [classes.<name>] table. The budget and
    the guards are not read here: they come from the runner's state (read_runner)."""
    try:
        data = tomllib.loads(ports.files.read_text(Path(path)))
    except (OSError, ValueError, RecursionError):  # RecursionError: a file nested too deep for the parser
        data = {}
    classes = _table(data, "classes")
    return {"retention_hours": _conf_num(data.get("retention_hours"), RETENTION_HOURS),
            "classes": {name: {"guaranteed": int(_conf_num(_table(classes, name).get("guaranteed"), guaranteed)),
                               "ceiling": int(_conf_num(_table(classes, name).get("ceiling"), ceiling))}
                        for name, (guaranteed, ceiling) in CLASS_SHARES.items()}}
