from __future__ import annotations

from typing import Protocol


class SeatRecord(Protocol):
    def live_address(self, seat: str) -> str | None: ...
