from typing import Protocol

from dan.model.driver_unavailable import DriverUnavailable


class CliProbe(Protocol):
    def probe(self, timeout: float = 30) -> DriverUnavailable | None:
        """Say why the CLI cannot run, or None. A failed run is answered, never raised."""
        ...
