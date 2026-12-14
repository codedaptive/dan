from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Guard:
    swap: float
    swap_max: float

    @property
    def swap_hold(self) -> bool:
        return self.swap > self.swap_max

    def hold(self, cls: str) -> str | None:
        """Why a class may start nothing at all: swap stops dev."""
        return "swap" if cls == "dev" and self.swap_hold else None
