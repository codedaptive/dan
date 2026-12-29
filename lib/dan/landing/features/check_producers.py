from __future__ import annotations

from dan.landing.features.refuse_feature import refuse_feature
from dan.ports.landing import LandingPorts


def check_producers(ports: LandingPorts, what: str, children: dict[str, dict], current: dict[str, str], wo: str,
                    producers: list[str]) -> None:
    """Refuse with bad-dependency, exit 3, a producer that wo may not depend on (SPEC v5.5 §17A steps 1 and 9): one
    that is no existing sibling or is withdrawn, and one that is wo or already depends on it."""
    for name in producers:
        if name not in children or children[current.get(name, name)]["state"] == "withdrawn":
            refuse_feature(ports, f"{what}: bad-dependency: {name} is not a sibling {wo} can depend on",
                           "bad-dependency")
        if _reaches(children, current, name, wo):
            refuse_feature(ports, f"{what}: bad-dependency: {wo} depending on {name} makes a cycle", "bad-dependency")


def _reaches(children: dict[str, dict], current: dict[str, str], start: str, target: str) -> bool:
    start = current.get(start, start)
    return start == target or any(
        _reaches(children, current, name, target) for name in children[start]["dependencies"])
