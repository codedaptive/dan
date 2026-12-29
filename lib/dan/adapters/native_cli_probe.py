from dan.model.driver_unavailable import DriverUnavailable
from dan.model.errors import ProcessError
from dan.ports.cli_probe import CliProbe
from dan.ports.proc import Proc


class NativeCliProbe(CliProbe):
    def __init__(self, proc: Proc, driver: str, path: str | None = None):
        self._proc = proc
        self._driver = driver
        self._path = driver if path is None else path

    def probe(self, timeout: float = 30) -> DriverUnavailable | None:
        try:
            result = self._proc.run([self._path, "--version"], timeout=timeout)
        except (ProcessError, OSError, ValueError) as e:
            detail = str(e) or "no detail"
            return DriverUnavailable(self._driver, f"{self._path} --version: {type(e).__name__}: {detail}")
        if result.returncode == 0:
            return None
        detail = (result.error_text() or result.text()).strip() or "no output"
        return DriverUnavailable(self._driver, f"{self._path} --version exited {result.returncode}: {detail}")
