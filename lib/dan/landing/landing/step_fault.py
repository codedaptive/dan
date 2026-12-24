import json
from pathlib import Path

from dan.failures.integration import step_failed
from dan.landing.landing.zone_verdict import ZONE_VERDICT
from dan.landing.queue.timing import is_test_step
from dan.landing.shared.slot_run import SlotRun
from dan.ports.landing import LandingPorts


def step_fault(ports: LandingPorts, folder: Path, result: dict) -> str | None:
    if not step_failed(result["outcome"]):
        return None
    if result["outcome"] == "QUEUE FAULT":
        return SlotRun.label(SlotRun.said(result["text"]), bool(result.get("slot_stopped")))
    for line in reversed(result["text"].splitlines()):
        if verdict := ZONE_VERDICT.match(line.strip()):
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
