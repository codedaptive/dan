from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class CloseDisposition:
    kind: Literal["removed", "kept", "clean-failed"]
    error: str = ""
    kept: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if (self.kind not in ("removed", "kept", "clean-failed") or not isinstance(self.kept, tuple)
                or bool(self.error) != (self.kind == "clean-failed") or bool(self.kept) != (self.kind == "kept")):
            raise ValueError(f"invalid close disposition: {self}")
