from __future__ import annotations

from dan.paths.env_name import env_name


def manifest_env(manifest) -> dict[str, str]:
    """The environment entry that names team manifest `manifest` to a child process."""
    return {env_name("CODETEAM_MANIFEST"): str(manifest)}
