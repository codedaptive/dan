from __future__ import annotations

from collections.abc import Iterable


def claimed_tickets(names: Iterable[str]) -> set[str]:
    return {name.removesuffix(".claim") for name in names if name.endswith(".claim") and not name.startswith(".")}
