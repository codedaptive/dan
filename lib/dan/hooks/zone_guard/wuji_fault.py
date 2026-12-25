"""WujiFault: a Wuji folder whose record is there but cannot be read (SPEC v5.5 §8). Stdlib only."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WujiFault:
    """The file that failed (the folder's wuji-folder.json, or its .git file) and why."""
    record: Path
    why: str

    @property
    def refusal(self) -> str:
        """One line naming the file and saying the folder needs cutting again."""
        return (f"`{self.record}` cannot be read ({self.why}): the guard refuses writes in this folder until it is "
                "cut again")
