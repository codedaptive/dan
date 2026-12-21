def slot_verdict(child_alive: bool, silent_s: float, ran_s: float, silence_s: float, wall_s: float) -> str:
    if ran_s >= wall_s:
        return "end"
    if silent_s >= silence_s:
        return "fault" if child_alive else "reap"
    return "keep"
