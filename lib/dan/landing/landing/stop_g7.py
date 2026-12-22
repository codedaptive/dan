import signal
from contextlib import suppress

from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts

_TERM_WAIT = 10.0
_KILL_WAIT = 5.0
_POLL = 0.2


def stop_g7(ports: LandingPorts, pid: int, birth: str | None) -> bool:
    """Stop the snapshotted G7 tree and confirm that every member exited."""
    proc = ports.proc
    if not _alive(ports, pid, birth):
        return True
    tree = {pid: birth if birth is not None else proc.birth(pid)}
    try:
        children = proc.descendants(pid)
    except ProcessError:
        return False
    for child in children:
        child_birth = proc.birth(child)
        if child_birth is not None:
            tree[child] = child_birth
        elif proc.pid_alive(child):
            return False
    return _stop_tree(ports, tree)


def _alive(ports: LandingPorts, pid: int, birth: str | None) -> bool:
    record = {"g7_started": True, "g7_pid": pid, "g7_birth": birth}
    return "g7_started" in without_dead_g7(ports, record)


def _stop_tree(ports: LandingPorts, tree: dict[int, str | None]) -> bool:
    proc, clock = ports.proc, ports.clock

    for sig, wait in ((signal.SIGTERM, _TERM_WAIT), (signal.SIGKILL, _KILL_WAIT)):
        for target, birth in reversed(tree.items()):
            if _alive(ports, target, birth):
                with suppress(ProcessError):
                    proc.signal(target, sig)
        deadline = clock.monotonic() + wait
        while any(_alive(ports, target, birth) for target, birth in tree.items()):
            remaining = deadline - clock.monotonic()
            if remaining <= 0:
                break
            clock.sleep(min(_POLL, remaining))
        else:
            return True
    return False
