from __future__ import annotations

from dataclasses import dataclass


@dataclass
class JoinState:
    wo: str
    bookmark: str
    partners: list[str]
    zone_before: str
    rebase_first: bool
