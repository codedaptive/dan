# queue_fields: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_fields(result: dict) -> dict:
    """A step result's "queued" (its build-queue wait, D433), "ran" (zone-tool's run, R-26), "build" (the build
    within that run, D585), and "start" and "end" (epoch seconds, D564), each only when the result has it; a value
    of 0 is kept. Stage 2 rows (stage2_record) and recheck rows (integration_result) carry them all."""
    return {key: result[key] for key in ("queued", "ran", "build", "start", "end") if result.get(key) is not None}
