from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class TwinStep:
    action: Literal["wait", "replace", "end"]
    code: int | None = None
    line: str | None = None

    @staticmethod
    def exit_code(code: object) -> int:
        return code if isinstance(code, int) and not isinstance(code, bool) else 1
