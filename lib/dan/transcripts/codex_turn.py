from dataclasses import dataclass


@dataclass(frozen=True)
class CodexTurn:
    ctx: int
    prompt: float | None
    error: str | None
    model: str | None
    reply: str
    cost: int | float | None
    quota: dict | None
    answer_at: float | None = None
    turn_end_at: float | None = None
