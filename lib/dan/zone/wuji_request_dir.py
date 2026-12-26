import errno
import sys
from pathlib import Path

from dan.paths.folder_record import folder_record
from dan.paths.record_name import RECORD_NAME
from dan.zone.constants import REFUSED

_GITDIR = "gitdir: "


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    try:
        line = ports.files.read_text(folder / ".git").partition("\n")[0].rstrip("\r")
        if not line.startswith(_GITDIR):
            return None
        git_dir = ports.files.resolve(folder / line[len(_GITDIR):])
    except (OSError, ValueError):
        return None
    path = git_dir / RECORD_NAME
    try:
        record = folder_record(ports.files.read_text(path))
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        reason = " ".join(str(error).split())
        print(f"zone-tool: the Wuji folder record {path} cannot be read ({reason}); "
              "the folder needs cutting again", file=sys.stderr)
        raise SystemExit(REFUSED) from error
    return git_dir if record.kind == "request" else None
