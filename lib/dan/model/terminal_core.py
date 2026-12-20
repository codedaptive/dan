from __future__ import annotations

from dataclasses import dataclass
import re

from dan.model.errors import TerminalError


@dataclass(frozen=True)
class TerminalCore:
    version: str
    generation: int
    installed_by: str | None = None

    def check(self) -> TerminalCore:
        match = re.match(r"(\d+)\.(\d+)\.(\d+)", self.version)
        if self.generation == 1 and match and tuple(map(int, match.groups())) >= (0, 1, 23):
            return self
        raise TerminalError("unsupported_core",
                            f"hc {self.version} generation {self.generation}; need >= 0.1.23 generation 1",
                            "hc update" if self.installed_by is None else f"update hc through {self.installed_by}")
