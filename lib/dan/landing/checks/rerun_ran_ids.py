import json
import re
from pathlib import Path

from dan.failures.failing_test_names import failing_test_names
from dan.landing.checks.bare_test_id import bare_test_id
from dan.ports.landing import LandingPorts

_RAN = (re.compile(r"^test (\S+) \.\.\. (?:ok|FAILED|ignored)\b"), re.compile(r"^[\d.]+s call\s+(.+?)\s*$"))


def rerun_ran_ids(ports: LandingPorts, folder: Path, result: dict) -> set[str]:
    """The bare IDs of the tests a rerun step ran, from the per-test lines in the full log of each record its output
    names (libtest's result lines, pytest's call durations, and every failing test the log names); empty when it
    names no record or one cannot be read."""
    ran: set[str] = set()
    for record_path in result.get("records") or []:
        path = folder / record_path
        try:
            record = json.loads(ports.files.read_text(path))
            log = ports.files.read_text(path.parent / record["log"])
        except (OSError, ValueError, KeyError, TypeError):
            return set()
        ran.update(match[1] for line in log.splitlines() for pattern in _RAN if (match := pattern.match(line.strip())))
        ran.update(failing_test_names(log))
    return {bare_test_id(test) for test in ran}
