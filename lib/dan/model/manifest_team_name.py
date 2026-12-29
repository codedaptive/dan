from collections.abc import Mapping
from pathlib import PurePath

from dan.model.team_name import team_name


def manifest_team_name(manifest: Mapping[str, object], path: str | PurePath) -> str:
    return team_name(manifest.get("product"), PurePath(path).stem)
