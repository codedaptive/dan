from dan.model.scheduler import START_GRACE_S
from dan.policy.at_input import AT_INPUT

from .constants import READY_STABLE_S


def ready(status: dict, st: dict, key: str, now: float) -> bool:
    rec = st.get(key, {})
    if status.get(key) not in AT_INPUT or rec.get("awaiting_turn") or rec.get("recovery_pending"):
        return False
    started_at = rec.get("starting_at")
    return bool(rec.get("first_turn_seen") or not started_at or now - started_at >= START_GRACE_S or (
        now - rec.get("state_since", now) >= READY_STABLE_S and now - started_at >= 2 * READY_STABLE_S))
