"""Seat definitions and the launch inputs shared with the session runtime."""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from dan.model.team import LanePaths, LaunchConfig, LaunchTarget, SeatData, TeamJson, Zone
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.mailstore import MailStore
from dan.ports.panes import Panes


class LandingTeam(Protocol):
    """The landing team's configuration and record operations."""
    cfg: dict
    lab: bool
    landing: str
    exchange: str
    root: Path
    repo: Path
    dir: Path
    manifest: Path
    m: dict
    zones: dict[str, list[str]]
    integration: str
    v55: bool
    base: str
    line: str
    store: Path

    def c(self, key, default): ...
    def wo_file(self, wo: str) -> Path: ...
    def land_file(self, name: str) -> Path: ...
    def wo(self, wo: str) -> dict: ...
    def save_wo(self, rec: dict) -> None: ...
    def notify(self, to: str, kind: str, text: str) -> None: ...
    def log(self, row: dict) -> None: ...


class SeatSource(Protocol):
    @property
    def data(self) -> SeatData: ...

    def inbox(self, key: str) -> Path: ...
    def team_json(self) -> TeamJson: ...
    def launch_target(self, team: TeamJson, key: str, resume_sid: str | None = None) -> LaunchTarget: ...
    def launch_config(self, key: str, target: LaunchTarget) -> LaunchConfig: ...
    def lane_paths(self, key: str, lane: Zone) -> LanePaths: ...
    def render_roles(self, team: TeamJson) -> None: ...


@dataclass(frozen=True)
class TeamPorts:
    files: Files
    clock: Clock
    seats: SeatSource
    tasks: Path
    log: Callable[[str], None]


@dataclass(frozen=True)
class AgentCheck:
    """Actions supplied by the scheduler for one agent check."""
    team: object
    store: MailStore
    herdr: Panes
    transcript: Callable[[dict], Path | None]
    stop: Callable[[object, dict, str], bool]
    log: Callable[[str], None]
    needs_observation: Callable[[], bool]
