def record_kill(rec: dict, now: float) -> None:
    rec.update(stopping_at=now, exit_confirmed=True, stop_reason="killed")
