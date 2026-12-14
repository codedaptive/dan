import json
from pathlib import Path


def read_json(files, path: Path):
    try:
        return json.loads(files.read_text(path))
    except (OSError, ValueError):
        return None
