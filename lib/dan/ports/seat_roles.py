from collections.abc import Mapping
from typing import Protocol


class SeatRoles(Protocol):
    def role(self, seat: str) -> str | None: ...
    def narrowing(self, seat: str) -> Mapping[str, str]: ...
