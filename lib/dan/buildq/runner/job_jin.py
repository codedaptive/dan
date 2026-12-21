from pathlib import Path
from typing import Callable

from dan.buildq.slot.ccjin_binary import ccjin_binary
from dan.ports.ccjin import Jin


class JobJin:
    def __init__(self, ports, jin_for: Callable[[str], Jin]) -> None:
        self.ports = ports
        self.jin_for = jin_for

    def start_prove(self, root: Path, *, env: dict, **kw) -> int:
        binary = ccjin_binary(self.ports, env) or ccjin_binary(self.ports) or "ccjin"
        return self.jin_for(binary).start_prove(root, env=env, **kw)
