"""A planned start, made now or held behind another session's start."""
from dan.policy.start_held import start_held
from dan.policy.start_resumes import start_resumes


def start_or_hold(rt, s, st: dict, now: float) -> bool:
    """Start s (resuming per start_resumes) unless another session's start holds it (start_held): then log the
    holder and start nothing. True when the start was made."""
    holder = start_held(st, s.key, now)
    if holder:
        # A start made earlier in this tick is stamped after now: it shows as 0 s ago.
        ago = max(0, int(now - st[holder]["starting_at"]))
        rt.log(f"start {s.display} held: {holder} started {ago}s ago and has not shown its first turn")
        return False
    return bool(rt.start(s, st, resume=start_resumes(st.get(s.key, {}), rt.team.cfg)))
