from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.wuji import Wuji


class HotfixTested:
    def __init__(self, wuji: Wuji) -> None:
        self.wuji = wuji

    def hotfix_tested(self, repo: Path, commit: str) -> bool:
        return "hotfix-tested" in self.wuji.list_evidence(repo, commit)
