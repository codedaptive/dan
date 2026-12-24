import json
import re
from pathlib import Path

from dan.failures.failing_test_names import failing_test_names
from dan.ports.landing import LandingPorts

_PHASE = re.compile(r"^[\d.]+s (setup|call|teardown)\s+(.+?)\s*$")
_ERROR = re.compile(r"^ERROR (\S+::\S+)")
_RANK = {"passed": 0, "skipped": 1, "failed": 2}
_SKIPPED = re.compile(r"\b(\d+) skipped\b.* in \d+(?:\.\d+)?s\b")


def rerun_ran_ids(ports: LandingPorts, folder: Path, result: dict) -> dict[str, str]:
    """Classify each test as passed, failed or skipped. An unreadable record invalidates the evidence."""
    ran: dict[str, str] = {}
    for record_path in result.get("records") or []:
        try:
            path = folder / record_path
            record = json.loads(ports.files.read_text(path))
            log = ports.files.read_text(path.parent / record["log"])
        except (OSError, ValueError, KeyError, TypeError):
            return {}
        for test, status in _log_results(log).items():
            if _RANK[status] > _RANK.get(ran.get(test, ""), -1):
                ran[test] = status
    return ran


def _log_results(log: str) -> dict[str, str]:
    failed = set(failing_test_names(log))
    called = set()
    seen = set()
    skipped = 0
    for line in log.splitlines():
        if phase := _PHASE.match(line.strip()):
            kind, test = phase.groups()
            seen.add(test)
            if kind == "call":
                called.add(test)
        elif error := _ERROR.match(line.strip()):
            failed.add(error[1])
        elif summary := _SKIPPED.search(line):
            skipped = int(summary[1])
    results = dict.fromkeys(seen, "skipped")
    if skipped <= len(seen - called - failed):
        results.update(dict.fromkeys(called, "passed"))
    results.update(dict.fromkeys(failed, "failed"))
    return results
