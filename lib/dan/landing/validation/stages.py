from __future__ import annotations

import errno
import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts
from dan.zone.storage import locked


@contextmanager
def restart_lock(ports: LandingPorts, qdir: Path) -> Iterator[Path]:
    rdir = qdir.parent / "restart"
    ports.files.ensure_folder(rdir)
    with locked(rdir / ".lock", mode=0o666, ports=ports):
        yield rdir


@contextmanager
def stage_admit(ports: LandingPorts, stage: str, name: str, qdir: Path | None = None) -> Iterator[None]:
    """Admit a stage run, recording it in restart/stages/ for as long as it runs; a pending build-queue restart does
    not hold it (D584). Under the lock it first removes the records of processes that are no longer alive."""
    with restart_lock(ports, qdir if qdir is not None else ports.buildq_dir()) as rdir:
        stages = rdir / "stages"
        ports.files.ensure_folder(stages)
        remove_dead_stages(ports, stages)
        row = {"stage": stage, "name": name, "pid": ports.pid, "started": now(ports)}
        path = stages / f"{ports.pid}-{next(ports.stage_sequence)}.json"
        ports.files.write_text(path, json.dumps(row) + "\n")
    # Admission protects the whole run; the flock protects only its check-and-write.
    try:
        yield
    finally:
        ports.files.remove(path, missing_ok=True)


def remove_dead_stages(ports: LandingPorts, stages: Path) -> None:
    for path in ports.files.glob(stages, "*.json"):
        try:
            row = json.loads(ports.files.read_text(path))
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
            continue                    # A stage may finish during the scan.
        if not ports.proc.pid_alive(row["pid"]):
            ports.files.remove(path, missing_ok=True)
