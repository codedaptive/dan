from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from dan.landing.features.refuse_feature import refuse_feature
from dan.model.feature import Feature
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts


def admit_feature_slot(ports: LandingPorts, what: str, feature: Feature, group: str, attempt_of: str | None,
                       local: Sequence[str]) -> str | None:
    """Admit a new child in group's slot: the first one, naming no predecessor, or the successor of the closed or
    withdrawn tip of the slot's one chain, and return that tip's order_state (None for a first child). The feature
    view gives only the slot's members and links. Refuses attempt-still-open when that tip is named and open,
    predecessor-unverified when its state is any other or cannot be read, and group-taken otherwise, also when a child
    of local, the slot's locally recorded ones, has no policy record."""
    held = {child.id: child for child in feature.children if child.group == group}
    named = _predecessor(attempt_of, held)
    if unrecorded := [name for name in local if name not in held]:
        refuse_feature(ports, f"{what}: group-taken: feature {feature.parent} slot {group} is held locally by "
                              f"{', '.join(unrecorded)}, which has no policy record; {named}", "group-taken")
    if attempt_of is None and not held:
        return None
    refusal = "group-taken"
    if attempt_of in held and _only_tip(feature, held) == attempt_of:
        read = getattr(ports.feature_policy, "order_state", None)
        state = read(attempt_of, store=ports.promotion_store) if read else None
        if state in ("closed", "withdrawn"):
            return state
        refusal = "attempt-still-open" if state == "open" else "predecessor-unverified"
        named += f"; order_state: {state or 'unavailable'}"
    refuse_feature(ports, f"{what}: {refusal}: feature {feature.parent} slot {group} is held by "
                          f"{', '.join(held) or 'no child'}; {named}", refusal)


def _predecessor(attempt_of: str | None, held: dict) -> str:
    if attempt_of is not None and attempt_of not in held:
        return f"missing predecessor: {attempt_of}"
    return f"predecessor named: {attempt_of or 'none'}"


def _only_tip(feature: Feature, held: dict) -> str | None:
    """The current attempt of the slot, or None when its children are not one chain inside the slot."""
    if any(child.attempt_of not in (None, *held) for child in held.values()):
        return None
    if any(child.attempt_of in held and child.id not in held for child in feature.children):
        return None
    slot = replace(feature, children=tuple(held.values()))
    try:
        tips = {slot.current_attempt(child) for child in held}
    except PolicyFault:
        return None
    return tips.pop() if len(tips) == 1 else None
