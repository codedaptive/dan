"""Persisted message kinds, flags and user-visible drop outcomes."""
from enum import StrEnum

RUNTIME = "RUNTIME"
FLAG_NO_TURN_NOTED = 1
FLAG_NO_WAKE = 2


class Drop(StrEnum):
    MISSING = "not dropped: no such message"
    DELIVERED = "not dropped: delivered and its turn has run (the session has it)"
    DROPPED = "dropped"

    @staticmethod
    def refusal(state: str | None, awaiting: bool = False) -> str | None:
        if state is None:
            return Drop.MISSING
        if state == "delivered":
            return None if awaiting else Drop.DELIVERED
        return None if state in ("queued", "held") else f"not dropped: already {state}"


def log_line(timestamp: str, mid: int, sender: str, kind: str, recipient: str, body: str) -> str:
    return (f"{timestamp[:16].replace('T', ' ')} | #{mid} | {sender} | {kind.upper()} {recipient} | "
            f"{' '.join(body.split())}\n")
