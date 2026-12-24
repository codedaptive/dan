from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class CodexPolicy:
    provider: str
    pinned: Mapping[str, object]
