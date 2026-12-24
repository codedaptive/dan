def held_record(ticket: str, started: float, finished: float) -> dict:
    """The --record fields of a call that ran on an inherited ticket: no wait, and this call's own run."""
    return {"ticket": ticket, "inherited": True, "submitted": None, "started": started, "finished": finished,
            "waited_s": 0, "ran_s": finished - started}
