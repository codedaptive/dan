from dan.model.errors import ProcessError
from dan.model.harness import Harness
from dan.model.harness.routes import CLI_NAMES
from dan.ports.proc import Proc

_VERSION_TIMEOUT_S = 10


def available_harnesses(proc: Proc) -> frozenset[Harness]:
    return frozenset(harness for harness, cli in CLI_NAMES.items() if _answers(proc, cli))


def _answers(proc: Proc, cli: str) -> bool:
    try:
        return proc.run((cli, "--version"), timeout=_VERSION_TIMEOUT_S, capture="discard").returncode == 0
    except ProcessError:
        return False
