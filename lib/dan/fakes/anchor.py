import os
from pathlib import Path

from dan.model.files import FilePath


def anchor(path: FilePath) -> Path:
    return Path(os.path.normpath(Path("/") / path))
