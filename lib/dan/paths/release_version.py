from __future__ import annotations

import tomllib


def release_version(text: str) -> str:
    project = tomllib.loads(text).get("project")
    if not isinstance(project, dict):
        raise ValueError("Expected a [project] table")
    version = project.get("version")
    if not isinstance(version, str):
        raise ValueError("Expected project.version to be a string")
    return version
