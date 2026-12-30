from dataclasses import dataclass


@dataclass(frozen=True)
class Rejection:
    order: str
    submission_id: str
    revision: str
    evidence: tuple[str, ...]
    at: str
    number: int | None = None
    disposition: str | None = None
