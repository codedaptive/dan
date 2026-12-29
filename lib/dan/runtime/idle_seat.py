from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from dan.ports.scheduler import Screen


class IdleSeat(NamedTuple):
    """herdr_product: the team name the owner check needs for a seat in a herdr pane; None at a recorded address."""
    name: str
    turn: int | None
    read: Callable[[], str]
    prompt: Callable[[str], bool | None]
    screen: Screen
    herdr_product: str | None = None
