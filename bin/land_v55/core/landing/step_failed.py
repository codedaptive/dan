# step_failed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_failed(outcome: str) -> bool:
    """Whether a step's outcome fails it: anything but PASS and SKIPPED (zone-tool's exit 8, no check to run)."""
    return outcome not in ("PASS", "SKIPPED")
