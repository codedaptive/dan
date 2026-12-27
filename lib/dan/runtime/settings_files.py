from __future__ import annotations

import json
from pathlib import Path

from dan.manifest.settings_files import settings_files as settings_paths


def settings_files(files, config_folder, cwd, isolate) -> list[tuple[Path, object]]:
    ignore = Path(cwd) / ".claude" / ".gitignore"
    seen = set()
    result: list[tuple[Path, object]] = []
    for path in settings_paths(cwd, config_folder, isolate, files.read_text(ignore) if files.exists(ignore) else None):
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
