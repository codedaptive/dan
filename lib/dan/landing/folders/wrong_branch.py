from pathlib import Path

from dan.model.errors import JjError


class WrongBranch(JjError):
    def __init__(self, tree: Path, actual: str | None, expected: str) -> None:
        super().__init__(f"{tree}: branch {actual or 'detached HEAD'}, expected {expected}")
