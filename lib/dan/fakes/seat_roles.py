from collections.abc import Mapping

from dan.ports.seat_roles import SeatRoles


class FakeSeatRoles(SeatRoles):
    def __init__(self, roles: Mapping[str, str],
                 narrowing: Mapping[str, Mapping[str, str]] | None = None) -> None:
        self._roles = roles
        self._narrowing = narrowing or {}

    def role(self, seat: str) -> str | None:
        return self._roles.get(seat)

    def narrowing(self, seat: str) -> Mapping[str, str]:
        return self._narrowing.get(seat, {})
