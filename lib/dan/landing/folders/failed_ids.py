import json
from pathlib import Path

from dan.failures.failing_test_names import failing_test_names
from dan.failures.integration import step_failed
from dan.ports.landing import LandingPorts


def failed_ids(ports: LandingPorts, folder: Path, step_results: list[dict]) -> list[str]:
    """Skip refusals and return distinct ids only when all remaining failures name tests in FAIL logs."""
    ids = []
    for row in step_results:
        if row["outcome"] == "REFUSED" or not step_failed(row["outcome"]):
            continue
        paths = row.get("records") or []
        if not paths:
            return []
        for record_path in paths:
            path = folder / record_path
            try:
                record = json.loads(ports.files.read_text(path))
                if not isinstance(record, dict) or record.get("result") != "FAIL":
                    return []
                names = failing_test_names(ports.files.read_text(path.parent / record["log"]))
            except (OSError, ValueError, KeyError, TypeError):
                return []
            if not names:
                return []
            ids.extend(names)
    return list(dict.fromkeys(ids))
