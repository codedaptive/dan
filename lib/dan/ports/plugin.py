"""The plugin inherits the focused herdr server and the invoking terminal."""
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .clock import Clock
from .files import Files, HomePaths
from .panes import Panes
from .proc import Proc


@dataclass(frozen=True)
class PluginPorts(HomePaths):
    files: Files
    clock: Clock
    proc: Proc
    panes: Panes
    environ: Mapping[str, str] = field(repr=False)
    home: Path
    cwd: Path
    python: str
    herdr: str
    open_team: Callable | None
    out: Callable
    prompt: Callable
    is_tty: Callable
    cbreak: Callable
    wait_key: Callable
