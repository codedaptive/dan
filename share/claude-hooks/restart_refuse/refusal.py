from collections.abc import Mapping

from restart_refuse.seat_mark import seat_mark


def refusal(d: dict, environ: Mapping[str, str]) -> str | None:
    """Why this lead start is refused, or None when it may go ahead (SPEC v5.5 §9 step 9).

    Only a seat's own Agent or Task call is refused. A subagent's call carries agent_id and a seat's
    own does not: the seat's running leads go on, and they start their crews.
    """
    if d.get("tool_name") not in ("Agent", "Task") or d.get("agent_id"):
        return None
    # creator hotfix 12-12 (Orc-Tao #33600): refusing starts while the mark stands kept busy seats
    # from cutting any work for hours (a busy seat is never idle, so the restart never came). The
    # mark no longer blocks a start; the loop still restarts the seat the next time it is idle.
    return None
    record = seat_mark(environ)
    if record is None:
        return None
    details = "".join(
        f"; {k}: {', '.join(map(str, v)) if isinstance(v, list) else v}"
        for k, v in record.items() if k.startswith("restart_") and k != "restart_pending"
    )
    return (f"Refused: seat {environ['CODETEAM_SESSION']} carries the restart mark restart_pending{details}. "
            f"It starts no new lead while the mark stands. Its running leads go on; the loop restarts this seat "
            f"once they have handed back. Do not retry this start: start the lead after the restart.")
