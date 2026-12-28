import errno
from pathlib import Path

from dan.model.errors import WujiRecordFault
from dan.paths.folder_record import folder_record
from dan.paths.record_path import record_path
from dan.paths.wuji_folder_record import WujiFolderRecord


def read_folder_record(files, folder: Path) -> tuple[Path, WujiFolderRecord] | None:
    path = record_path(files, folder)
    if path is None:
        return None
    try:
        text = files.read_text(path)
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ENOTDIR):
            return None
        raise WujiRecordFault(path, str(error)) from error
    except ValueError as error:
        raise WujiRecordFault(path, str(error)) from error
    try:
        return path, folder_record(text)
    except ValueError as error:
        raise WujiRecordFault(path, str(error)) from error
