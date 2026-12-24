from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Union

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files


def link_log(files: Files, clock: Clock, path: Union[str, Path], sender: str,
             kind: str, to: str, text: str) -> str:
    line = f"{datetime.fromtimestamp(clock.now()):%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {text}\n"
    files.ensure_folder(Path(path).parent)
    files.append(path, line)
    return line
