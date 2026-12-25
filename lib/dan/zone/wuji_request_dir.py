"""Reads a folder's .git file and the wuji-folder.json record in the git dir it names."""
import errno
import json
import sys
from pathlib import Path

from dan.zone.constants import REFUSED

_GITDIR = "gitdir: "


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    """The git dir of a Wuji request folder, or None when folder has no Wuji record or one of another kind.

    Prints one line to stderr and exits REFUSED when the record is there but cannot be read or parsed."""
    try:
        line = ports.files.read_text(folder / ".git").partition("\n")[0].rstrip("\r")
        if not line.startswith(_GITDIR):
            return None
        git_dir = ports.files.resolve(folder / line[len(_GITDIR):])
    except (OSError, ValueError):
        return None
    path = git_dir / "wuji-folder.json"
    try:
        record = json.loads(ports.files.read_text(path))
        if not isinstance(record, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        reason = " ".join(str(error).split())
        print(f"zone-tool: the Wuji folder record {path} cannot be read ({reason}); "
              "the folder needs cutting again", file=sys.stderr)
        raise SystemExit(REFUSED) from error
    return git_dir if record.get("kind") == "request" else None
