from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from dan.hooks.canonical_install import canonical_install

if TYPE_CHECKING:
    from collections.abc import Mapping
    from dan.model.team import Team
    from dan.ports.files import Files


def _expand(path: str, home: Path, files: Files) -> str:
    return files.expand_home(path, str(home)) if path.startswith("~") else path


@dataclass(frozen=True)
class TeamPlace:
    files: Files
    home: Path
    swt: str
    ct_home: Path
    lane_dir: Path | None
    team_root: Path | None
    explicit_manifest: str
    manifest: str

    @classmethod
    def of(cls, env: Mapping[str, str], files: Files) -> TeamPlace:
        home = Path(env["HOME"])
        swt = _expand(env.get("CODETEAM_SWT", ""), home, files)
        ct_home = Path(_expand(str(Path(env.get("CODETEAM_HOME", canonical_install(home)))), home, files))
        lane_dir = Path(swt).parent if swt else None
        team_root = lane_dir.parent.parent if lane_dir else None
        explicit = _expand(env.get("CODETEAM_MANIFEST", ""), home, files)
        name = team_root.name.removeprefix("team-") if team_root else ""
        return cls(files, home, swt, ct_home, lane_dir, team_root, explicit,
                   explicit or str(ct_home / "teams" / f"{name}.toml"))

    def expand(self, path: str) -> str:
        return _expand(path, self.home, self.files)

    def read_manifest(self) -> Team:
        return self._team

    def strict_manifest(self) -> Team:
        if team := self.read_manifest():
            return team
        if not self.explicit_manifest and not self.files.exists(self.manifest):
            return {}
        return self.files.read_manifest(self.manifest, binary=True)

    @cached_property
    def _team(self) -> Team:
        try:
            return self.files.read_manifest(self.manifest, binary=True)
        except (OSError, ValueError, RuntimeError):
            return {}

    def pick_args(self) -> tuple[Team, str, Path, Path]:
        return self.read_manifest(), self.manifest, self.team_root / "team", self.home
