import sys
from pathlib import Path
from typing import NoReturn

from dan.model.errors import WujiRecordFault
from dan.paths.read_folder_record import read_folder_record
from dan.zone.constants import REFUSED


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    try:
        found = read_folder_record(ports.files, folder)
    except WujiRecordFault as fault:
        _refuse(fault.path, fault.reason, fault)
    if found is None:
        return None
    path, record = found
    if record.kind != "request":
        return None
    try:
        return ports.files.resolve(path.parent)
    except (OSError, ValueError):
        return None


def _refuse(path: Path, reason: str, cause: Exception) -> NoReturn:
    reason = " ".join(reason.split())
    print(f"zone-tool: {path} cannot be read ({reason}); "
          "the folder needs cutting again", file=sys.stderr)
    raise SystemExit(REFUSED) from cause
