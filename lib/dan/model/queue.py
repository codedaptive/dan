"""Build queue settings and the result of reinstalling a launch job."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class Config:
    budget: float
    swap_max: float
    retention_hours: float
    slot_cost: float
    shares: dict
    land_jobs: float = 6


@dataclass(frozen=True)
class ReinstallResult:
    installed: bool
    reason: str | None = None
