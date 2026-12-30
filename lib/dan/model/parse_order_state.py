from collections.abc import Mapping

from dan.model.order_state import OrderState
from dan.model.policy_fault import PolicyFault


def parse_order_state(record: Mapping) -> OrderState:
    match record:
        case {"state": "cut" | "joined" | "zone_tested" | "pushed"}:
            return "open"
        case {"state": "closed" | "withdrawn" as state}:
            return state
    raise PolicyFault("unreadable-json")
