from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    subject: str
    date: str
    who: str
    text: str
    replaced: str | None = None
