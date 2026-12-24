import json
from pathlib import Path

from dan.landing.landing.outcomes import ZONE_TEST_SUMMARY
from dan.ports.landing import LandingPorts


def step_verdict(ports: LandingPorts, outcome: str, text: str) -> str:
    if outcome != "PASS":
        return outcome
    summaries = ZONE_TEST_SUMMARY.findall(text)
    if not summaries or any(verdict != "NO TESTS" for verdict, _ in summaries):
        return outcome
    for _, path in summaries:
        try:
            record = json.loads(ports.files.read_text(Path(path)))
        except (OSError, ValueError, RecursionError):
            return outcome
        if not isinstance(record, dict) or record.get("result") != "NO TESTS":
            return outcome
    return "NO TESTS"
