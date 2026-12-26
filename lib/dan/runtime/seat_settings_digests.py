from typing import Protocol

from dan.ports.files import Files

from .settings_digests import settings_digests


class _Ports(Protocol):
    files: Files


class _Session(Protocol):
    ports: _Ports

    def seat_files(self, t, team) -> dict: ...


def seat_settings_digests(session: _Session, t, team) -> dict[str, dict[str, str]]:
    seats = session.seat_files(t, team)["seats"]
    return {
        seat: settings_digests(session.ports.files, groups["restart"]["settings"]) for seat, groups in seats.items()
    }
