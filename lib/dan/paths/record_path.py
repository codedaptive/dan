import errno
from pathlib import Path

from dan.model.errors import WujiRecordFault
from dan.paths.record_name import RECORD_NAME

_GITDIR = "gitdir: "


def _info(files, path: Path):
    try:
        return files.info(path)
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        raise WujiRecordFault(path, str(error)) from error


def record_path(files, folder: Path) -> Path | None:
    source = folder / ".git"
    info = _info(files, source)
    if info is None or info.is_dir:
        return None
    try:
        line = files.read_text(source).partition("\n")[0].rstrip("\r")
    except (OSError, ValueError) as error:
        raise WujiRecordFault(source, str(error)) from error
    if not line.startswith(_GITDIR) or line == _GITDIR:
        return None
    record = folder / line[len(_GITDIR):] / RECORD_NAME
    return None if _info(files, record) is None else record
