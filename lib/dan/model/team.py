"""Team manifest tables and the runtime's session and configuration data."""
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict


class Zone(TypedDict, total=False):
    name: str
    path: str
    glob: str
    owns: list[str]
    deps: list[str]
    jin_checks: dict


class Team(TypedDict, total=False):
    """A manifest may be partial. Each program decides which keys it requires."""
    product: str
    repo: str
    base: str
    mode: str
    integration: str
    exchange: str
    worktree_root: str
    lanes: list[Zone]
    seats: dict[str, str]
    assistants: list[dict]
    land: dict
    v2: dict
    session_cache_ttl: str
    env: dict[str, str]
    orchestrator_owns: list[str]
    orchestrator_jin_checks: dict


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


@dataclass
class Session:
    key: str            # "orc", an assistant's name, or a lane's name
    display: str        # Orc-Smoke, Kong, Coord-alpha
    kind: str           # "staff" or "lane"
    agent: str          # herdr agent name, also the pane label
    cwd: Path
