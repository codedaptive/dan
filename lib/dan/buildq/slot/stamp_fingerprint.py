import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import store_job
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.bounded_queue_lock import bounded_queue_lock
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.tree_fingerprint import tree_fingerprint
from dan.model.errors import LockStall


def stamp_fingerprint(ports: SlotPorts, q: Path, jf: Path | None, name: str) -> None:
    if jf is None or name not in SHARED_RUNNING:
        return
    try:
        fingerprint = tree_fingerprint(ports)
    except Exception:
        fingerprint = None
    try:
        with bounded_queue_lock(ports, q, jf.stem):
            job = json.loads(ports.files.read_text(jf))
            job.update(fingerprint=fingerprint, stamped=True)
            store_job(ports, q, job["ticket"], job)
    except LockStall as e:
        lock_wait_fault(ports, e, purpose="stamp the tree fingerprint", outcome="the build runs unstamped")
    except Exception:
        pass
