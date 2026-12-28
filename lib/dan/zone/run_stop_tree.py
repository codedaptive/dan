import signal

from dan.zone.ports import Ports


def stop_tree(pid: int, grace: float, *, ports: Ports) -> int:
    ports.proc.kill_tree(pid, signal.SIGTERM)
    rc = ports.proc.wait(pid, timeout=grace)
    if rc is None:
        ports.proc.kill_tree(pid, signal.SIGKILL)
        rc = ports.proc.wait(pid)
        assert rc is not None
    return rc
