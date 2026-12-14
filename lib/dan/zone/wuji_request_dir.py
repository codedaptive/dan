"""wuji_request_dir: share/claude-hooks/zone_guard/wuji_folder.py's read of a request folder, minus its lane check."""
import json
from pathlib import Path

_GITDIR = "gitdir: "


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    """The git dir folder's .git file names when its wuji-folder.json is of kind "request", else None: files only."""
    try:
        line = ports.files.read_text(folder / ".git").partition("\n")[0].rstrip("\r")
        if not line.startswith(_GITDIR):
            return None
        # git resolves a relative gitdir against the folder holding the .git file.
        git_dir = ports.files.resolve(folder / line[len(_GITDIR):])
        record = json.loads(ports.files.read_text(git_dir / "wuji-folder.json"))
    except (OSError, ValueError):   # a .git folder reads as OSError; ValueError: bad JSON or not UTF-8
        return None
    return git_dir if isinstance(record, dict) and record.get("kind") == "request" else None
