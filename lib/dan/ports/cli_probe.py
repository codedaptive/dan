from typing import Protocol

from dan.model.driver_unavailable import DriverUnavailable
from dan.model.errors import ProcessError
from dan.ports.proc import Proc


class CliProbe(Protocol):
    def __init__(self, proc: Proc, path: str, driver: str):
        self._proc = proc
        self._path = path
        self.driver = driver

    def probe(self) -> DriverUnavailable | None:
        """Say why the CLI cannot run, or None. A failed run is answered, never raised."""
        try:
            result = self._proc.run([self._path, "--version"], timeout=30)
        except (ProcessError, OSError, ValueError) as e:
            detail = str(e) or "no detail"
            return DriverUnavailable(self.driver, f"{self._path} --version: {type(e).__name__}: {detail}")
        if result.returncode == 0:
            return None
        detail = (result.error_text() or result.text()).strip() or "no output"
        return DriverUnavailable(self.driver, f"{self._path} --version exited {result.returncode}: {detail}")
