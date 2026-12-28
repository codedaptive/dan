import errno
import sys
from pathlib import Path
from typing import NoReturn

from dan.model.errors import WujiRecordFault
from dan.paths.folder_record import folder_record
from dan.paths.record_name import RECORD_NAME
from dan.paths.record_path import record_path
from dan.zone.constants import REFUSED


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    try:
        record = record_path(ports.files, folder)
        if record is None:
            return None
        git_dir = ports.files.resolve(record.parent)
    except WujiRecordFault as fault:
        _refuse(fault.path, fault.reason, fault)
    except (OSError, ValueError):
        return None
    path = git_dir / RECORD_NAME
    try:
        kind = folder_record(ports.files.read_text(path)).kind
    except (OSError, ValueError) as error:
        if isinstance(error, OSError) and error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        _refuse(path, str(error), error)
    return git_dir if kind == "request" else None


def _refuse(path: Path, reason: str, cause: Exception) -> NoReturn:
    reason = " ".join(reason.split())
    print(f"zone-tool: {path} cannot be read ({reason}); "
          "the folder needs cutting again", file=sys.stderr)
    raise SystemExit(REFUSED) from cause
