from functools import lru_cache
from pathlib import Path
from typing import Callable

from dan.buildq.slot.ccjin_binary import ccjin_binary
from dan.ports.ccjin import Jin

KEPT_BATCHES = 64


class JobJin:
    def __init__(self, ports, jin_for: Callable[..., Jin]) -> None:
        self.ports = ports
        self.jin_for = jin_for
        self.batch_for = lru_cache(maxsize=KEPT_BATCHES)(lambda operation_id, worktree: ports.ting_sync(operation_id))

    def start_prove(self, root: Path, *, env: dict, operation_id: str | None = None, **kw) -> int:
        binary = ccjin_binary(self.ports, env) or ccjin_binary(self.ports) or "ccjin"
        batch = self.batch_for(operation_id or self.ports.clock.new_sid(), self.ports.files.realpath(root))
        return self.jin_for(binary, sync=batch).start_prove(root, env=env, **kw)
