from .settings_digests import settings_digests


def seat_settings_digests(session, t, team) -> dict[str, dict[str, str]]:
    seats = session.seat_files(t, team)["seats"]
    return {
        seat: settings_digests(session.ports.files, groups["restart"]["settings"]) for seat, groups in seats.items()
    }
