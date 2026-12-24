from __future__ import annotations

from dan.buildq.slot.slot_always import SlotAlways


class SlotFault(Exception):
    def __init__(self, code: int, why: str) -> None:
        super().__init__(" ".join(why.splitlines()))
        self.code = code

    def line(self) -> str:
        return f"{SlotAlways.PREFIX} {self}"
