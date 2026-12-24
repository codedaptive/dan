from __future__ import annotations

from collections.abc import Mapping

from .manifest_stem import manifest_stem
from .team import TEAM

DEFAULT = TEAM


def team_name(env: Mapping[str, str]) -> str:
    manifest = env.get("CODETEAM_MANIFEST", "")
    return manifest_stem(manifest) if manifest.strip() else DEFAULT
