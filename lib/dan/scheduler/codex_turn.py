from dataclasses import dataclass


@dataclass(frozen=True)
class CodexTurn:
    ctx: int
    prompt: float | None
    error: str | None
    model: str | None
