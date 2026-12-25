from dataclasses import dataclass


@dataclass(frozen=True)
class Handoff:
    seat: str
    written_at: str
    text: str

    @property
    def date(self) -> str:
        return self.written_at[:10]
