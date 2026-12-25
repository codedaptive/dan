import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import queue_lock, store_job
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.tree_fingerprint import tree_fingerprint


def stamp_fingerprint(ports: SlotPorts, q: Path, jf: Path | None, name: str) -> None:
    if jf is None or name not in SHARED_RUNNING:
        return
    try:
        fingerprint = tree_fingerprint(ports)
    except Exception:
        fingerprint = None
    try:
        with queue_lock(ports, q):
            job = json.loads(ports.files.read_text(jf))
            job.update(fingerprint=fingerprint, stamped=True)
            store_job(ports, q, job["ticket"], job)
    except Exception:
        pass
