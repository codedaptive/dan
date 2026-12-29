from dan.ports.cli_probe import CliProbe
from dan.ports.proc import Proc


class Agy(CliProbe):
    def __init__(self, proc: Proc, path: str = "agy"):
        super().__init__(proc, path, "agy")
