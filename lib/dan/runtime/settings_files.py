from __future__ import annotations

import json
from pathlib import Path


def settings_files(files, config_folder, cwd, isolate) -> list[tuple[Path, object]]:
    folder = Path(cwd) / ".claude"
    paths = [folder / "settings.json"]
    ignore = folder / ".gitignore"
    if not files.exists(ignore) or files.read_text(ignore).strip() != "*":
        paths.append(folder / "settings.local.json")
    if not isolate:
        paths.append(config_folder / "settings.json")
    seen = set()
    result: list[tuple[Path, object]] = []
    for path in paths:
        if not files.exists(path):
            continue
        resolved = files.resolve(path)
        if resolved in seen:
            continue
        seen.add(resolved)
        try:
            result.append((path, json.loads(files.read_text(path))))
        except (ValueError, OSError) as error:
            result.append((path, error))
    return result
