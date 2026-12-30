from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.folders.read_close_history import read_close_history
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts


def require_fresh_close_history(ports: LandingPorts, *, order: str) -> None:
    """For an order with no saved replay input, before any fresh write: return when its history reads as empty, else
    refuse proof-unavailable (exit 3)."""
    try:
        history = read_close_history(ports, order=order, store=ports.promotion_store)
    except PolicyFault as fault:
        reason = f"history ({fault.outcome})"
    else:
        if not history:
            return
        reason = f"saved replay input, with history already holding {', '.join(fact.kind for fact in history)}"
    refuse_feature(ports, f"{order}: proof-unavailable: {reason}", "proof-unavailable")
