"""read_runner: the build queue runner's state from queue-runner.json."""
import json
import math
from pathlib import Path

from ._conf_num import _conf_num
from ._int import _int
from ._is_number import _is_number
from .live_fields import live_fields

# The numbers and holds read from the runner's state file, each None unless the runner is live; and how old its
# beat may be before the runner counts as stale (the runner's own default of $CODETEAM_BUILDQ_STALE).
RUNNER_NUMBERS = ("budget", "used", "load", "load_max", "swap", "swap_max")
RUNNER_HOLDS = ("load_hold", "swap_hold")
RUNNER_STALE_S = 60


def _finite(value):
    """Whether value is a number that is not nan or infinite. json.loads accepts both, and a whole number too big
    for a float is not finite for the arithmetic that follows."""
    try:
        return _is_number(value) and math.isfinite(float(value))
    except OverflowError:
        return False


def _runner(state, **fields):
    return {"state": state, "pid": None, "beat_age_s": None,
            **{k: None for k in RUNNER_NUMBERS + RUNNER_HOLDS}, **fields}


def read_runner(ports, path, alive_pids, now):
    """The build queue runner as queue-runner.json shows it. state is "none" (no file), "?" (a file that cannot be
    read, is not a JSON object or has no numeric beat), "stale" (the beat is older than $CODETEAM_BUILDQ_STALE
    seconds, 60 by default, or its pid is not in alive_pids) or "live". Only a live runner gives its numbers
    (finite ones; a hold only when it is a bool) and, when its file has a "teams" object, "teams": each team's
    {"running", "waiting"} job counts, the entries that are not two counts of 0 or more dropped. Of any other
    runner the deck shows nothing it cannot vouch for, and it has no "teams" key. Only reads: no lock of the
    runner's is taken or tested."""
    try:
        data = json.loads(ports.files.read_text(Path(path)))
    except OSError as error:
        return _runner("none" if error.errno == 2 else "?")
    except (ValueError, RecursionError):
        return _runner("?")
    if not isinstance(data, dict) or not _finite(data.get("beat")):
        return _runner("?")
    pid, age = _int(data.get("pid")), now - data["beat"]
    gone = alive_pids is not None and pid is not None and pid not in alive_pids
    if age > _conf_num(ports.environ.get("CODETEAM_BUILDQ_STALE"), RUNNER_STALE_S) or gone:
        return _runner("stale", pid=pid, beat_age_s=age)
    return _runner("live", pid=pid, beat_age_s=age, **live_fields(data, RUNNER_NUMBERS, RUNNER_HOLDS, _finite))
