"""Requests for landing reviews."""
from dan.landing.shared.commands import MADE_BY
from dan.ports.landing import LandingPorts


def tool_made_reason(rec: dict, messages: list[str], *, ports: LandingPorts) -> str | None:
    if rec.get("made_by") == "codeteam-land" and all(MADE_BY in message.splitlines() for message in messages):
        return "made by codeteam-land"
    return None
