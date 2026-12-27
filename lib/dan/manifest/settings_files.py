from __future__ import annotations

from pathlib import Path


def settings_files(seat_folder: Path, config_folder: Path, isolate: bool, ignore_text: str | None) -> list[Path]:
    claude = Path(seat_folder) / ".claude"
    paths = [claude / "settings.json"]
    if ignore_text is None or ignore_text.strip() != "*":
        paths.append(claude / "settings.local.json")
    if not isolate:
        paths.append(Path(config_folder) / "settings.json")
    return paths
