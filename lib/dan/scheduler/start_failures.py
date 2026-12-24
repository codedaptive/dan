from dan.model.scheduler import START_GRACE_S


def start_failures(rec: dict, status: str, now: float, first: bool) -> None:
    started = rec.get("starting_at")
    if status != "absent" and started is not None:
        rec["up_start"] = started
    if first or status != "absent":
        rec["failed_starts"] = 0
        return
    if started is None or rec.get("up_start") == started or now - started < START_GRACE_S:
        return
    if rec.get("counted_start_at") != started:
        rec["failed_starts"] = rec.get("failed_starts", 0) + 1
        rec["counted_start_at"] = started
