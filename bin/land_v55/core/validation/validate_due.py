# validate_due: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validate_due(rows: list[dict], target: str | None, now_ts: float, retry_s: float) -> bool:
    """Whether target needs a validation run now: not when it is the last validated commit, nor when its newest row is
    "broken" or "unproven" (validate_one already ran it once more and reported it), nor when its newest row
    could not run ("error", "toolchain") less than retry_s ago."""
    if target is None or target == last_validated(rows):
        return False
    latest = next((row for row in reversed(rows) if row["commit"] == target), None)
    if latest and latest["result"] in ("broken", "unproven"):
        return False
    return not (latest and latest["result"] in ("error", "toolchain")
                and now_ts - dt.datetime.fromisoformat(latest["time"]).timestamp() < retry_s)
