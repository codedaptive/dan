"""Encoding shared by cold-start log writers and the file port."""
from __future__ import annotations

from dan.model.errors import TextError


def record_bytes(data: str | bytes) -> bytes:
    try:
        return data.encode("utf-8") if isinstance(data, str) else data
    except UnicodeEncodeError as error:
        raise TextError(str(error)) from error
