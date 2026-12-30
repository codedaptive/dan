from dan.model.files import FilePath
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts

_DECIDING = {"join": "revision", "zone-test-pass": "revision", "push-verified": "pushed"}


def read_close_history(ports: LandingPorts, *, order: str, store: FilePath | None) -> tuple:
    """order's lifecycle facts in history order. PolicyFault when there is no store, no history, or a fact without its
    deciding field."""
    if store is None:
        raise PolicyFault("missing-store")
    history = ports.feature_policy.lifecycle_facts(order, store=store)
    if history is None:
        raise PolicyFault("history-unavailable")
    for fact in history:
        if not getattr(fact, _DECIDING.get(fact.kind, ""), None):
            raise PolicyFault("malformed-entry", str(fact.kind))
    return tuple(history)
