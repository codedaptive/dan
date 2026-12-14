"""read_job: one build queue job file's listed fields, and the classes and states a job can have."""
import json
from pathlib import Path

from ._int import _int
from ._is_number import _is_number

# The build queue's classes in the order the panel lists them, and the states a job file can be in.
QUEUE_CLASSES = ("full", "post", "pre", "dev")
JOB_STATES = ("queued", "running", "done", "broken")
# The fields copied from a job file into the snapshot. A whitelist: `env` (it can hold secrets) and `command` are
# never copied, and a field the runner adds later reaches the screen only once it is listed here.
JOB_FIELDS = ("ticket", "class", "key", "worktree", "team", "session", "submitted", "started", "finished", "pid",
              "state", "cost", "estimated_start", "kind", "position", "hold")
JOB_NUMBERS = ("submitted", "started", "finished", "cost", "estimated_start")
JOB_INTS = ("pid", "position")
JOB_TEXTS = ("kind", "hold")


def _number(value):
    return value if _is_number(value) else None


def _text(value):
    return value if isinstance(value, str) else None


def read_job(ports, path):
    """A job file of the build queue as a dict of JOB_FIELDS (a field the file lacks is None), or None when the file
    cannot be read or is not a job: not a JSON object, a state outside JOB_STATES or a class outside QUEUE_CLASSES.
    The ticket is the file's name when the file gives none. A time or cost that is not a number, a pid or position
    that is not an int and a kind or hold that is not text is None, so a row written oddly cannot fail a
    calculation later. The file is only read."""
    try:
        data = json.loads(ports.files.read_text(Path(path)))
    except (OSError, ValueError, RecursionError):  # RecursionError: a file nested too deep for the parser
        return None
    if not isinstance(data, dict) or data.get("state") not in JOB_STATES or data.get("class") not in QUEUE_CLASSES:
        return None
    job = {k: data.get(k) for k in JOB_FIELDS}
    job.update({k: _number(job[k]) for k in JOB_NUMBERS})
    job.update({k: _int(job[k]) for k in JOB_INTS})
    job.update({k: _text(job[k]) for k in JOB_TEXTS})
    if not isinstance(job["ticket"], str):
        job["ticket"] = Path(path).name.removesuffix(".json")
    return job
