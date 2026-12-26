from pathlib import Path

from dan.model.files import FilePath
from dan.ports.files import Files


def expand_user(files: Files, path: FilePath) -> Path:
    return Path(files.expanduser(str(path)))
