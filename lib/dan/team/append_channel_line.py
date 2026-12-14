from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files


def append_channel_line(files: Files, clock: Clock, path: Path, sender: str, kind: str, to: str, text: str) -> None:
    """Append one line in v1's channel log format (bin/land_v55/session/say/post.py) to `path`, making its folder;
    the text's whitespace runs become single spaces."""
    files.ensure_folder(path.parent)
    stamp = dt.datetime.fromtimestamp(clock.now())
    files.append(path, f"{stamp:%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {' '.join(text.split())}\n")
