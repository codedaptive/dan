from dataclasses import dataclass


@dataclass(frozen=True)
class ModelFamilyMismatch:
    assigned: str
    reported: str

    def __str__(self) -> str:
        return f"model family mismatch: assigned {self.assigned}, reported {self.reported}"
