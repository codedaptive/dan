import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.paths.env_name import env_name
from dan.ports.files import Files
from dan.ports.team import LandingTeam


class LandingManifests:
    def __init__(self, files: Files) -> None:
        self._files = files
        self._active: Path | None = None
        self.teams: dict[Path, LandingTeam] = {}

    @contextmanager
    def scope(self, manifest: str | Path) -> Iterator[None]:
        key = env_name("CODETEAM_MANIFEST")
        previous = os.environ.get(key)
        outer = self._active
        expanded = self._files.expanduser(str(manifest), strict=True)
        self._active = Path(self._files.realpath(expanded))
        try:
            os.environ[key] = os.path.abspath(expanded)
            yield
        finally:
            self._active = outer
            if previous is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = previous

    @property
    def current(self) -> LandingTeam:
        if self._active is not None:
            return self.teams[self._active]
        if len(self.teams) != 1:
            raise RuntimeError("Feature records require a single team or an active manifest scope")
        return next(iter(self.teams.values()))
