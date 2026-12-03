# step_failed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_failed(outcome: str) -> bool:
    """Whether a step's outcome fails it: anything but PASS and SKIPPED (zone-tool's exit 8, or the SKIPPED line
    zone-tool prints when submit exits 8 (zonetool #24683, pending on main): no check to run)."""
    return outcome not in ("PASS", "SKIPPED")
