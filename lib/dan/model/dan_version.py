from functools import cache
from pathlib import Path

from dan.model.release_version import release_version


@cache
def dan_version() -> str:
    try:
        text = (Path(__file__).resolve().parents[3] / "pyproject.toml").read_text(encoding="utf-8")
        return release_version(text)
    except (OSError, ValueError):
        return "unknown"
