import tomllib
from pathlib import Path

from ..team.seat_name import seat_name


def say_hint(target: tuple[Path, str] | None, sender: str, kind: str, text: str) -> str:
    recipient = "<its orchestrator>"
    if target and target[1] == "orc":
        try:
            recipient = seat_name(tomllib.loads(target[0].read_text()), "orchestrator")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            pass
    return f'codeteam2 say <its manifest> general {sender} {kind} {recipient} "{text}"'
