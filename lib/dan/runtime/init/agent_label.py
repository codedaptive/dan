from pathlib import Path

from dan.model.jobs import PREFIX


def agent_label(manifest: Path, name: str) -> str:
    return f"{PREFIX}.dan.{manifest.stem}.{name}"
