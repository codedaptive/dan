import errno
import sys
from pathlib import Path
from types import SimpleNamespace

from dan.model.errors import WujiRecordFault
from dan.paths.folder_record import folder_record
from dan.paths.record_name import RECORD_NAME
from dan.paths.record_path import record_path
from dan.zone.constants import REFUSED


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    files = SimpleNamespace(
        exists=lambda path: path.name == RECORD_NAME or ports.files.exists(path),
        is_dir=ports.files.is_dir,
        read_text=ports.files.read_text,
    )
    try:
        record = record_path(files, folder)
        if record is None:
            return None
        git_dir = ports.files.resolve(record.parent)
    except (WujiRecordFault, OSError, ValueError):
        return None
    path = git_dir / RECORD_NAME
    try:
        kind = folder_record(ports.files.read_text(path)).kind
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        reason = " ".join(str(error).split())
        print(f"zone-tool: the Wuji folder record {path} cannot be read ({reason}); "
              "the folder needs cutting again", file=sys.stderr)
        raise SystemExit(REFUSED) from error
    return git_dir if kind == "request" else None
