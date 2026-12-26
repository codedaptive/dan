from pathlib import Path

from dan.model.errors import WujiRecordFault
from dan.paths.record_name import RECORD_NAME

_GITDIR = "gitdir: "


def record_path(files, folder: Path) -> Path | None:
    source = folder / ".git"
    if not files.exists(source) or files.is_dir(source):
        return None
    try:
        line = files.read_text(source).rstrip("\r\n")
    except (OSError, ValueError) as error:
        raise WujiRecordFault(source, str(error)) from error
    if not line.startswith(_GITDIR) or line == _GITDIR:
        return None
    record = folder / line[len(_GITDIR):] / RECORD_NAME
    return record if files.exists(record) else None
