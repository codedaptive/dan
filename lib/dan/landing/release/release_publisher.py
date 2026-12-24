from pathlib import Path
from typing import Protocol


class ReleasePublisher(Protocol):
    def clear_prerelease(self, repo: Path, tag: str) -> None: ...
