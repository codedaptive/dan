import signal
import sys
from contextlib import suppress

from dan.model.errors import ProcessError
from dan.zone.ports import Ports


def stop_tree(pid: int, grace: float, *, ports: Ports) -> int:
    def signal_tree(sig: int) -> None:
        try:
            ports.proc.kill_tree(pid, sig)
        except ProcessError as error:
            print(f"zone-test: stop: ps failed to list processes under {pid} ({' '.join(str(error).splitlines())}); "
                  f"signalled {pid} only, its children may survive", file=sys.stderr, flush=True)
            with suppress(ProcessError):
                ports.proc.signal(pid, sig)

    signal_tree(signal.SIGTERM)
    rc = ports.proc.wait(pid, timeout=grace)
    if rc is None:
        signal_tree(signal.SIGKILL)
        rc = ports.proc.wait(pid)
        assert rc is not None
    return rc
