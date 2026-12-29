from dan.ports.cli_probe import CliProbe
from dan.ports.proc import Proc


class Grok(CliProbe):
    driver = "grok"

    def __init__(self, proc: Proc, path: str = "grok"):
        self._proc = proc
        self._path = path
