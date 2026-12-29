from __future__ import annotations

from dan.landing.features.refuse_feature import refuse_feature
from dan.ports.landing import LandingPorts


def refuse_existing(ports: LandingPorts, features: dict, wo: str) -> None:
    """Refuse, exit 3, an id that a parent or child of any feature already has (SPEC v5.5 §17A step 9): record-exists
    for the same id, id-clash for one that differs only in case. No feature order is cut again."""
    taken = [*features, *(child["id"] for feature in features.values() for child in feature["children"])]
    if wo in taken:
        refuse_feature(ports, f"wo-cut {wo}: record-exists", "record-exists")
    if wo.casefold() in (name.casefold() for name in taken):
        refuse_feature(ports, f"wo-cut {wo}: id-clash", "id-clash")
