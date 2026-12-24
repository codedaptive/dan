import json
from pathlib import Path


def wuji_record_at(files, git_dir: str | Path) -> dict | None:
    try:
        record = json.loads(files.read_text(Path(git_dir) / "wuji-folder.json"))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) else None
