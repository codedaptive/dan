import json
import re
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.queue.timing import is_test_step
from dan.ports.landing import LandingPorts

_VERDICT = re.compile(r"zone-test: (HUNG(?=$|:| \()|(?:PASS|FAIL|BROKEN|SKIPPED)(?=$|[ :(]))")


def step_fault(ports: LandingPorts, folder: Path, result: dict) -> str | None:
    if not step_failed(result["outcome"]):
        return None
    for line in reversed(result["text"].splitlines()):
        if verdict := _VERDICT.match(line.strip()):
            if verdict[1] == "BROKEN":
                return "zone-test: BROKEN"
            break
    if not is_test_step(result["name"]):
        return None
    if not result.get("records"):
        return "failed test step named no record"
    for record in result["records"]:
        path = folder / record
        try:
            json.loads(ports.files.read_text(path))
        except (OSError, ValueError):
            return f"record {path} cannot be read"
    return None
