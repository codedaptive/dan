"""Team manifest tables and the runtime's session and configuration data."""
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict


class Zone(TypedDict, total=False):
    name: str
    path: str
    glob: str
    workdir: str
    ref: str
    repo: str
    test: str
    owns: list[str]
    deps: list[str]


class TeamJson(TypedDict):
    lanes: dict[str, Zone]


class Team(TypedDict, total=False):
    """A manifest may be partial. Each program decides which keys it requires."""
    product: str
    repo: str
    base: str
    mode: str
    integration: str
    exchange: str
    trust: bool
    max_awake_lanes: int
    worktree_root: str
    lanes: list[Zone]
    seats: dict[str, str]
    assistants: list[dict]
    land: dict
    v2: dict
    disk: dict
    session_cache_ttl: str
    env: dict[str, str]
    orchestrator_owns: list[str]


class RuntimeSettings(TypedDict):
    herdr_session: str
    swap_idle_min: float
    blocked_alert_min: float
    poll_s: float
    gather_s: float
    warm_s: float
    idle_exit_min: float
    idle_mode: str
    typing_guard: bool
    draft_alert_min: float
    patrol_min: float
    mirror_min: float
    mail_in_first_prompt: bool
    retry_watchdog: bool
    save_push: bool
    save_push_reason: str


@dataclass
class Session:
    key: str            # "orc", an assistant's name, or a lane's name
    display: str        # Orc-Smoke, Kong, Coord-alpha
    kind: str           # "staff" or "lane"
    agent: str          # herdr agent name, also the pane label
    cwd: Path


@dataclass(frozen=True)
class TeamView:
    """One snapshot of the task lists used by a team's launch environments."""
    product: str
    cfg: dict
    seat_lists: dict[str, str]


@dataclass
class LaunchConfig:
    """Shared launch inputs before the loop applies its own flags and exports."""
    flags: list[str]
    settings: dict
    exports: list[tuple[str, str | None]]
    path_head: list[str]
    mcp_file: Path


@dataclass(frozen=True)
class SeatData:
    """Manifest inputs shared by all the seats, independent of the live team.json."""
    manifest: Team
    root: Path
    home: Path
    workcrews: Path
    staff: tuple[str, ...]
    assistants: dict[str, dict]
    general: Path
    assistant_channels: dict[str, Path]


@dataclass(frozen=True)
class LaunchTarget:
    cwd: Path
    display: str
    agent: str
    role: Path
    mode: str
    model: str | None
    session_dir: Path
    claude_bin: str
    transcript: Path | None = None
    harness: str = "claude_code"


@dataclass(frozen=True)
class LanePaths:
    worktree: Path
    ledger: Path
    exchange: Path | None


@dataclass(frozen=True)
class TeamSettings:
    lane_cap: str
    claude_json: Path
    install_record: dict | Exception
