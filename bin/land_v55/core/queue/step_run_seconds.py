# step_run_seconds: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_run_seconds(row: dict) -> float:
    """A step's run time (R-35): its own run as zone-tool gave it ("ran"), else its seconds less its build-queue
    wait; less its build either way, never below 0. A row without "build" counts its whole run (D585)."""
    build = row.get("build") or 0
    if "ran" in row:
        return max(0.0, row["ran"] - build)
    return max(0.0, row["seconds"] - (row.get("queued") or 0) - build)
