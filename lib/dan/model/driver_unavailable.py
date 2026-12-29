from dataclasses import dataclass


@dataclass(frozen=True)
class DriverUnavailable:
    driver: str
    reason: str

    def __post_init__(self):
        if not self.reason.strip():
            object.__setattr__(self, "reason", f"{self.driver} is unavailable and gave no reason")
