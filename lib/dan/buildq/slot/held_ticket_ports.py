from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files
    from dan.ports.proc import Proc


class HeldTicketPorts(Protocol):
    env: dict[str, str]
    expand: Callable[[str | Path], Path]
    root: Path
    files: Files
    clock: Clock
    proc: Proc
    pid: int
