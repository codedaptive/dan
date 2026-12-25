"""Evidence owned by the session runtime, and the inputs to a patrol round."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from dan.model.patrol import BranchLeftovers, LaneStates

from .clock import Clock
from .files import Files
from .git import GitHistory
from .proc import Proc


class PatrolTeam(Protocol):
    """Session data needed by landing checks."""
    root: Path
    repo: str | Path
    m: dict
    backup_prefix: str
    integration_branch: str


class Ledger(Protocol):
    def patrol_team(self, team) -> PatrolTeam: ...
    def begin_round(self) -> None: ...
    def lane_states(self, team, lane, record, now, transcript: str) -> LaneStates: ...
    def has_rows(self, team, lane, record, now, transcript) -> bool: ...
    def lead_paths(self, team, lane, ids) -> list[Path]: ...
    def landing_holds(self, team, path) -> bool: ...
    def awaited(self, team, lane) -> set[str]: ...
    def ledger_dir(self, team, lane, record) -> Path: ...
    def someone_inside(self, path) -> bool: ...
    def last_activity(self, path) -> float: ...
    def branch_leftovers(self, team, snapshot) -> BranchLeftovers: ...


@dataclass(frozen=True)
class PatrolPorts:
    files: Files
    clock: Clock
    git: GitHistory
    session_git: GitHistory  # The branch log uses the session library’s Git search path.
    proc: Proc
    ledger: Ledger
