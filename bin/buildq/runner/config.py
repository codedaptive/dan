from dataclasses import dataclass


@dataclass
class Config:
    budget: float
    swap_max: float
    retention_hours: float
    slot_cost: float
    shares: dict
    land_jobs: float = 6
