"""Data crossing the file interface."""
import errno
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dan.model.errors import FileError, TextError

FilePath = str | Path
Decoding = Literal["strict", "replace", "ignore"]


@dataclass(frozen=True)
class FileInfo:
    size: int
    mtime_ns: int
    inode: int
    mode: int
    is_dir: bool
    is_file: bool

    @property
    def mtime(self) -> float:
        return self.mtime_ns / 1_000_000_000


def check_range(path: FilePath, offset: int, limit: int | None) -> None:
    if not 0 <= offset < 2**63 or (limit is not None and not 0 <= limit < 2**63):
        raise FileError(errno.EINVAL, "Invalid byte range", str(path))


def record_bytes(data: str | bytes) -> bytes:
    try:
        return data.encode("utf-8") if isinstance(data, str) else data
    except UnicodeEncodeError as error:
        raise TextError(str(error)) from error


def record_text(data: bytes, errors: Decoding) -> str:
    """Match text-mode universal newlines, including a lone carriage return."""
    try:
        return data.decode("utf-8", errors).replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as error:
        raise TextError(str(error)) from error
