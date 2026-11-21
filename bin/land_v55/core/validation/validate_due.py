# validate_due: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validate_due(rows: list[dict], target: str | None, now_ts: float, retry_s: float) -> bool:
    if target is None or target == last_validated(rows):
        return False
    latest = next((row for row in reversed(rows) if row["commit"] == target), None)
    return not (latest and latest["result"] in ("error", "toolchain")
                and now_ts - dt.datetime.fromisoformat(latest["time"]).timestamp() < retry_s)
