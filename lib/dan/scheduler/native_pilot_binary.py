"""The local stand-in for runtime's native_pilot_binary."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.harness import Harness
from dan.ports.files import Files
from dan.ports.proc import Proc

_VERSION_TIMEOUT_SECONDS = 10


def native_pilot_binary(harness: Harness, record_path: str | Path, *, files: Files, proc: Proc,
                        read_record: Callable[..., dict]) -> str:
    if harness not in (Harness.AGY, Harness.GROK):
        raise _unavailable(harness, "unsupported-harness")
    binary = _recorded_binary(harness, record_path, files, read_record)
    if not Path(binary).is_absolute() or not files.executable(binary):
        raise _unavailable(harness, "binary-missing")
    try:
        result = proc.run([binary, "--version"], timeout=_VERSION_TIMEOUT_SECONDS)
    except ProcessError as error:
        raise _unavailable(harness, "version-failed") from error
    if result.returncode != 0:
        raise _unavailable(harness, "version-failed")
    return binary


def _recorded_binary(harness: Harness, record_path: str | Path, files: Files,
                     read_record: Callable[..., dict]) -> str:
    if not record_path:
        raise _unavailable(harness, "record-error")
    try:
        record = read_record(record_path, files=files)
    except (OSError, ValueError) as error:
        raise _unavailable(harness, "record-error") from error
    if not record["exists"]:
        raise _unavailable(harness, "record-error")
    entry = record["harness_bin"].get(harness.value)
    if entry is None:
        raise _unavailable(harness, "unrecorded")
    return entry["path"]


def _unavailable(harness: Harness, reason: str) -> ValueError:
    return ValueError(f"{harness.value}-unavailable: {reason}")
