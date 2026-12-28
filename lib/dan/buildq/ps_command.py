from types import EllipsisType

from dan.buildq.slot.ps_guard import PsGuard
from dan.buildq.slot.ps_timeout import PS_TIMEOUT_S
from dan.model.errors import ProcessError
from dan.ports.proc import Proc


def ps_command(proc: Proc | PsGuard, pid: int, *, missing: str | None = "",
               unknown: str | None | EllipsisType = ...) -> str | None:
    try:
        result = proc.run(["ps", "-ww", "-o", "command=", "-p", str(pid)], timeout=PS_TIMEOUT_S)
    except ProcessError:
        return missing if unknown is ... else unknown
    return result.text().strip() if result.returncode == 0 else missing
