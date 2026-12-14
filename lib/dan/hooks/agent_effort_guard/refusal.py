from collections.abc import Mapping

from dan.hooks.agent_effort_guard.seat_mark import seat_mark


def refusal(ctx, d: dict, environ: Mapping[str, str]) -> str | None:
    """The restart mark schedules an idle restart and permits new leads."""
    if d.get("tool_name") not in ("Agent", "Task") or d.get("agent_id"):
        return None
    # creator hotfix 12-12 (Orc-Tao #33600): refusing starts while the mark stands kept busy seats
    # from cutting any work for hours (a busy seat is never idle, so the restart never came). The
    # mark no longer blocks a start; the loop still restarts the seat the next time it is idle.
    return None
    record = seat_mark(ctx, environ)
    if record is None:
        return None
    details = "".join(
        f"; {k}: {', '.join(map(str, v)) if isinstance(v, list) else v}"
        for k, v in record.items() if k.startswith("restart_") and k != "restart_pending"
    )
    return (f"Refused: seat {environ['CODETEAM_SESSION']} carries the restart mark restart_pending{details}. "
            f"It starts no new lead while the mark stands. Its running leads go on; the loop restarts this seat "
            f"once they have handed back. Do not retry this start: start the lead after the restart.")
