"""Read-only inputs of one deck, shared by the terminal and the web collector."""
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .clock import Clock
from .files import Files, HomePaths
from .mailstore import MailStore
from .panes import Panes
from .proc import Proc
from .terminals import Terminals


@dataclass(frozen=True)
class DeckPorts(HomePaths):
    files: Files
    clock: Clock
    proc: Proc
    environ: Mapping[str, str] = field(repr=False)
    home: Path
    open_panes: Callable[[str], Panes]
    read_mail: Callable[[Path], AbstractContextManager[MailStore]]
    manifest: Callable[[Path], object]
    open_team: Callable[[Path], object]
    disk_free_gib: Callable[[Path], float | None]
    open_terminals: Callable[[Mapping[str, str]], Terminals | None]


class Screen(Protocol):
    """The active curses window, supplied by the program."""
    def getmaxyx(self) -> tuple[int, int]: ...
    def erase(self) -> None: ...
    def addstr(self, y: int, x: int, text: str, attr: int) -> None: ...
    def refresh(self) -> None: ...
    def timeout(self, milliseconds: int) -> None: ...
    def getch(self) -> int: ...


class Terminal(Protocol):
    """Colour and key operations the deck uses from curses."""
    KEY_UP: int
    KEY_DOWN: int
    KEY_ENTER: int
    COLORS: int
    COLOR_BLUE: int
    COLOR_CYAN: int
    COLOR_GREEN: int
    COLOR_MAGENTA: int
    COLOR_RED: int
    COLOR_YELLOW: int
    A_NORMAL: int
    A_BOLD: int
    A_DIM: int

    def curs_set(self, visibility: int) -> int: ...
    def start_color(self) -> None: ...
    def use_default_colors(self) -> None: ...
    def init_pair(self, pair: int, foreground: int, background: int) -> None: ...
    def color_pair(self, pair: int) -> int: ...
