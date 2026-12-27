from pathlib import Path

from dan.model.jobs import PREFIX


def agent_label(manifest: Path, kind: str) -> str:
    return f"{PREFIX}.dan.{manifest.stem}.{kind}"
