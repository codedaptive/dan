from dataclasses import dataclass

from dan.model.team_memory_error import TeamMemoryError


@dataclass(frozen=True)
class Decision:
    subject: str
    date: str
    who: str
    text: str
    replaced: str | None = None

    def check(self) -> None:
        for field in ("subject", "date", "who", "text", "replaced"):
            value = getattr(self, field) or ""
            if "".join(value.splitlines()) != value:
                raise TeamMemoryError(f"decision {field} holds a line break")
            if field in ("subject", "date", "who") and " | " in value + " ":
                raise TeamMemoryError(f'decision {field} holds " | "')
