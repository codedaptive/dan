from dataclasses import dataclass


@dataclass(frozen=True)
class DriverUnavailable:
    driver: str
    reason: str
