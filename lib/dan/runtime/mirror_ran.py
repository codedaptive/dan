import json
from pathlib import Path

from dan.ports.files import Files


def mirror_ran(files: Files, home: Path) -> bool:
    """Whether the team's mirror has recorded a successful run in <home>/v2/mirror-success.json."""
    try:
        json.loads(files.read_text(home / "v2" / "mirror-success.json"))
    except (OSError, ValueError):
        return False
    return True
