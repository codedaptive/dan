from typing import Protocol

from dan.model.driver_unavailable import DriverUnavailable
from dan.model.errors import ProcessError
from dan.ports.proc import Proc


class CliProbe(Protocol):
    driver: str
    _proc: Proc
    _path: str

    def probe(self) -> DriverUnavailable | None:
        """Run `<path> --version` and say why the CLI cannot run, or None. A failed run is answered, never raised."""
        try:
            result = self._proc.run([self._path, "--version"], timeout=30)
        except ProcessError as e:
            return DriverUnavailable(self.driver, str(e))
        if result.returncode == 0:
            return None
        detail = (result.error_text() or result.text()).strip()
        return DriverUnavailable(self.driver, f"{self._path} --version exited {result.returncode}: {detail}")
