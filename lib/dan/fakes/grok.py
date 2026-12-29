from dan.model.driver_unavailable import DriverUnavailable
from dan.ports.cli_probe import CliProbe


class FakeGrok(CliProbe):
    driver = "grok"

    def __init__(self, reason: str | None = None):
        self.reason = reason

    def probe(self, timeout: float = 30) -> DriverUnavailable | None:
        return None if self.reason is None else DriverUnavailable(self.driver, self.reason)
