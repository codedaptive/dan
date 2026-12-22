"""Build queue settings and the result of reinstalling a launch job."""
from __future__ import annotations
from dataclasses import dataclass

SINGLE_WAIT = "zone-test: a run is already going in this worktree; waiting for its result"


@dataclass
class Config:
    budget: float
    swap_max: float
    retention_hours: float
    slot_cost: float
    shares: dict
    land_jobs: float = 6
    ccjin_slots: int = 2
    ccjin_dev_share: int = 2


@dataclass(frozen=True)
class ReinstallResult:
    installed: bool
    reason: str | None = None
