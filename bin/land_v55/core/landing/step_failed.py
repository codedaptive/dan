# step_failed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_failed(outcome: str) -> bool:
    """Whether a step's outcome fails it: anything but PASS and SKIPPED. SKIPPED (step_outcome: zone-tool's exit 8,
    or its SKIPPED line, no check to run) reaches here only for a zone that holds no test file, or a step whose zone
    the caller does not know: no_check_judge makes a zone-test step that holds tests and selected no check a FAIL."""
    return outcome not in ("PASS", "SKIPPED")
