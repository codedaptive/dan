from dan.ports.cli_probe import CliProbe
from dan.ports.proc import Proc


class Agy(CliProbe):
    driver = "agy"

    def __init__(self, proc: Proc, path: str = "agy"):
        self._proc = proc
        self._path = path
