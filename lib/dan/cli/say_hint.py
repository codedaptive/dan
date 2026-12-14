from pathlib import Path

from dan.manifest.seats import loop_seat_name as seat_name

from .peers import peer_data


def say_hint(ports, target: tuple[Path, str] | None, sender: str, kind: str, text: str) -> str:
    recipient = "<its orchestrator>"
    if target and target[1] == "orc":
        data = peer_data(ports, target[0])
        if data is not None:
            recipient = seat_name(data, "orchestrator")
    return f'codeteam2 say <its manifest> general {sender} {kind} {recipient} "{text}"'
