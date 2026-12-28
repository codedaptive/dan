"""Effects used by team sessions and the companion command line tools."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, TextIO

from .clock import Clock
from .files import BackupMarker, Files, HomePaths
from .git import HistoryGit
from .launchd import Launchd
from .proc import Proc
from .seat_record import SeatRecord
from .terminals import Terminals


class CommandResult(Protocol):
    returncode: int
    stdout: str | bytes | None
    stderr: str | bytes | None


class SpawnOwned(Protocol):
    """Start an admitted command and return its wait status, or 127 on failure to start."""

    def __call__(self, cmd: list[str], exit_status: Callable[[int], int]) -> int: ...


class RunCommand(Protocol):
    """Keep inherited stdin, text decoding and checked-exit semantics of the session commands."""

    def __call__(
        self,
        argv,
        *,
        capture_output: bool = False,
        check: bool = False,
        text: bool = False,
        errors: str | None = None,
        cwd=None,
        env=None,
        shell: bool = False,
    ) -> CommandResult: ...


@dataclass
class SweepState:
    cwds: list[str] | None = None
    remote_heads: dict = field(default_factory=dict)


@dataclass(kw_only=True)
class CheckPorts(HomePaths):
    stdout: Callable[[], TextIO]
    files: Files
    proc: Proc
    home: Path
    root: Path
    catalog: Path
    uid: int
    env: Mapping[str, str] = field(repr=False)
    find_tool: Callable
    package_checks: Callable
    record_ignore_checks: Callable
    failure: Callable


@dataclass(kw_only=True)
class ManifestPorts:
    stdout: Callable[[], TextIO]
    files: Files
    here: Path
    session_team: Callable
    landing_team: Callable
    history_problem: Callable


@dataclass(kw_only=True)
class ContinuePorts:
    files: Files
    clock: Clock
    home: Path
    state: Path
    log: Path
    session: str
    plain: Callable
    prompt: str
    open_team: Callable
    open_panes: Callable
    identity_refused: Callable
    open_terminals: Callable[[str], Terminals | None]
    open_seat_record: Callable[[Any], SeatRecord]


@dataclass
class Backup:
    system: Callable[[], str]
    mark: BackupMarker


@dataclass(kw_only=True)
class WorktreePorts:
    files: Files
    proc: Proc


@dataclass(kw_only=True)
class BackupPorts(WorktreePorts):
    backup: Backup


@dataclass(kw_only=True)
class RuntimePorts(BackupPorts, HomePaths):
    proc: Proc = field(init=False)
    clock: Clock
    env: Mapping[str, str] = field(repr=False)
    checkout: Path
    python: str
    arguments: Callable[[], list[str]]
    platform: str
    system: str
    run: RunCommand
    command_error: type[Exception]
    timeout_error: type[Exception]
    stdout: Callable[[], TextIO]
    stderr: Callable[[], TextIO]
    read_input: Callable[[], str]
    pid: Callable[[], int]
    parent_pid: Callable[[], int]
    kill: Callable[[int, int], None]
    waitpid: Callable
    spawn_owned: SpawnOwned
    replace_process: Callable
    which: Callable
    mkdir: Callable
    touch: Callable
    rmdir: Callable
    copy_tree: Callable
    remove_tree: Callable
    walk: Callable
    archive: Callable
    find_tool: Callable
    route_away: Callable
    land_module: Callable
    open_team: Callable
    open_panes: Callable
    plugin_writer: Callable
    workspace: Callable
    agent_name: Callable
    package_rules: tuple[tuple[str, ...], Callable]
    process_tools: Callable
    agents: Path
    home: Path
    launchd: Launchd
    resume_limit: int
    history: Callable = field(init=False)
    zit_try_lock: Callable = field(init=False)
    git: HistoryGit = field(init=False, repr=False, compare=False)
    read_tail: Callable
    wall_reader: Callable
    state: SweepState = field(default_factory=SweepState)


class Session(Protocol):
    """The context needed by session operations before command composition."""
    ports: RuntimePorts
    TOOL_DIR: Path

    def zone_folders(self, t, lanes: dict) -> list[Path]: ...
