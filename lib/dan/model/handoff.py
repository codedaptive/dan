import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Handoff:
    seat: str
    written_at: str
    text: str

    def __post_init__(self) -> None:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", self.written_at):
            object.__setattr__(self, "written_at", f"{self.written_at}T00:00:00Z")

    @property
    def date(self) -> str:
        return self.written_at[:10]
