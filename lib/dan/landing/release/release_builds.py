from pathlib import Path
from typing import Protocol

from dan.model.release_build import ReleaseBuild


class ReleaseBuilds(Protocol):
    def release_build(self, repo: Path, commit: str) -> ReleaseBuild: ...
