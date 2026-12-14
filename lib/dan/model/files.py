"""Data crossing the file interface."""
from __future__ import annotations

import errno
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Union

from dan.model.errors import FileError, TextError

FilePath = Union[str, Path]
Decoding = Literal["strict", "replace", "ignore"]


@dataclass(frozen=True)
class FileInfo:
    size: int
    mtime_ns: int
    inode: int
    mode: int
    is_dir: bool
    is_file: bool
    atime_ns: int | None = None
    birth: float | None = None

    @property
    def atime(self) -> float:
        return self.mtime if self.atime_ns is None else self.atime_ns / 1e9

    @property
    def mtime(self) -> float:
        return self.mtime_ns / 1_000_000_000


def check_range(path: FilePath, offset: int, limit: int | None) -> None:
    if not 0 <= offset < 2**63 or (limit is not None and not 0 <= limit < 2**63):
        raise FileError(errno.EINVAL, "Invalid byte range", str(path))


def record_text(data: bytes, errors: Decoding) -> str:
    """Match text-mode universal newlines, including a lone carriage return."""
    try:
        return data.decode("utf-8", errors).replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as error:
        raise TextError(str(error)) from error
