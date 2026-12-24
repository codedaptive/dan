from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WujiRecord:
    git_dir: Path
    record: dict

    @property
    def kind(self) -> object:
        return self.record.get("kind")

    @property
    def zone(self) -> object:
        return self.record.get("zone")
