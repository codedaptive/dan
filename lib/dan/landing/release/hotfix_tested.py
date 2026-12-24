from pathlib import Path
from typing import Protocol


class HotfixTested(Protocol):
    def hotfix_tested(self, repo: Path, commit: str) -> bool: ...
