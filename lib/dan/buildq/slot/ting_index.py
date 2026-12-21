from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dan.buildq.slot.index_ready import IndexReady
from dan.model.errors import ProcessError

if TYPE_CHECKING:
    from dan.ports.proc import Proc

STATUS_TIMEOUT = 30.0


class TingIndex(IndexReady):
    def __init__(self, proc: Proc, binary: str) -> None:
        self.proc = proc
        self.binary = binary

    def ready(self, folder: str) -> bool:
        try:
            result = self.proc.run([self.binary, "status", "--json", folder], timeout=STATUS_TIMEOUT,
                                   capture="both", stdin=b"")
        except ProcessError as error:
            return error.timeout is None
        if result.returncode == 75:
            return False
        try:
            answer = json.loads(result.stdout)
        except ValueError:
            return True
        if not isinstance(answer, dict):
            return True
        if answer.get("indexBuild") == "building":
            return False
        if answer.get("initialized") is not True:
            return True
        index = answer.get("index")
        return (answer.get("rebuildInProgress") is False and isinstance(index, dict)
                and index.get("state") == "complete")
