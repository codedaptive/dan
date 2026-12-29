from dan.ports.cli_probe import CliProbe
from dan.ports.proc import Proc


class Grok(CliProbe):
    def __init__(self, proc: Proc, path: str = "grok"):
        super().__init__(proc, path, "grok")
