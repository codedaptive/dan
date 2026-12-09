"""The wait rows (wait_rows) v1.lane_states counted as parked, which the patrol leaves out of its parked line."""


def wait_rows_parked(waiting, active, dead, states) -> int:
    """How many of the rows named in waiting (the lane's wait_rows) v1.lane_states counted as parked: active, dead and
    states are its own. A row it judged has a key in states; one in neither active nor dead is parked
    unless it has leads and every one handed back (v1's _judge, bin/land_v55/session/runtime/lane_states.py)."""
    return sum(1 for name in waiting
               if name in states and name not in active and name not in dead
               and not (states[name] and all(lead[1] == "handed back" for lead in states[name])))
