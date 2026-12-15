from __future__ import annotations

import errno
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.shared.commands import die, now
from dan.ports.landing import LandingPorts
from dan.zone.storage import locked


@contextmanager
def restart_lock(ports: LandingPorts, qdir: Path) -> Iterator[Path]:
    rdir = qdir.parent / "restart"
    ports.files.ensure_folder(rdir)
    with locked(rdir / ".lock", mode=0o666, ports=ports):
        yield rdir


@contextmanager
def stage_admit(ports: LandingPorts, stage: str, name: str, qdir: Path | None = None,
                holds: tuple[str, list[str]] | None = None, team: str | None = None) -> Iterator[None]:
    """Admit a stage run, recording it in restart/stages/ for as long as it runs; a pending build-queue restart does
    not hold it (D584). Under the lock it first removes the records of processes that are no longer alive.
    holds=(team key, work orders): the run works in those work orders' trees and records, so it is refused while a
    live run of the same team holds any of them (Orc-Tessera #4090, D394: a second land of a work order mid Stage 2
    read the set's merge in its tree and was refused for another member's files).
    team (a team key, the same kind of value as holds[0]): recorded as the record's team with no hold check and no wos,
    so a run that holds nothing can still name its team (running_batch_wos reads it). When holds is also given,
    holds[0] is the team recorded."""
    with restart_lock(ports, qdir if qdir is not None else ports.buildq_dir()) as rdir:
        stages = rdir / "stages"
        ports.files.ensure_folder(stages)
        remove_dead_stages(ports, stages)
        row = {"stage": stage, "name": name, "pid": ports.pid, "started": now(ports)}
        if team:
            row["team"] = team
        if holds:
            for other in stage_holders(ports, rdir, *holds):
                wo = next(w for w in holds[1] if w in other["wos"])
                die(ports, f"{wo}: a land of it is already running (pid {other['pid']}, {other['stage']} {other['name']}, "
                    f"since {other['started']}). Its tree stays on that run's merge until it ends: wait for its result, "
                    f"or stop it with `kill -TERM {other['pid']}` (never -9), which puts the tree back on its branch.")
            row.update(team=holds[0], wos=list(holds[1]))
        path = stages / f"{ports.pid}-{next(ports.stage_sequence)}.json"
        ports.files.write_text(path, json.dumps(row) + "\n")
    # Admission protects the whole run; the flock protects only its check-and-write.
    try:
        yield
    finally:
        ports.files.remove(path, missing_ok=True)


def stage_wos(row: dict) -> list[str]:
    """The work orders a stage record holds: its wos, or, for a land recorded before D394 (no team, no wos), the names
    in its Stage 2 name "check of a, b" (D401: the next land puts a set merge back, so such a land must hold too)."""
    if "wos" in row:
        return row["wos"]
    name = row.get("name", "")
    return name.removeprefix("check of ").split(", ") if row.get("stage") == "Stage 2" and name.startswith("check of ") \
        else []


def stage_holders(ports: LandingPorts, rdir: Path, team_key: str, wos: list[str], alive: Callable[[int], bool] | None = None) -> list[dict]:
    """The live admissions of other processes for team_key that hold any of wos; a dead one is skipped here and
    removed at admission (stage_admit). A record from before D394 has no team and counts for every team."""
    if alive is None:
        alive = ports.proc.pid_alive
    held = []
    for path in sorted(ports.files.glob(rdir / "stages", "*.json")):
        try:
            row = json.loads(ports.files.read_text(path))
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
            continue                    # A stage may finish during the scan.
        if (row.get("team", team_key) == team_key and row["pid"] != ports.pid and set(stage_wos(row)) & set(wos)
                and alive(row["pid"])):
            held.append(row)
    return held


def running_batch_wos(ports: LandingPorts, team_key: str) -> set[str]:
    """The work orders of team_key's integration batch running now: queue_batch admits it as a Stage 2 stage record
    named "integration step of a, b, c" (dan.integration.queue_batch) with team (the manifest path) and no wos
    key, so the members come from the name. The restart/stages folder is the machine's, shared by every team, so a
    record whose team is another team's does not count: the same work-order name may be running there. A record with
    no team key (one stage_admit wrote without team or holds) counts for every team, as in stage_holders. Only a record
    whose process is alive counts; a record that vanished or cannot be read mid-write is skipped."""
    prefix = "integration step of "
    wos = set()
    for path in ports.files.glob(ports.buildq_dir().parent / "restart" / "stages", "*.json"):
        try:
            row = json.loads(ports.files.read_text(path))
        except (OSError, ValueError):
            continue
        name = row.get("name") or ""
        if name.startswith(prefix) and row.get("team", team_key) == team_key and ports.proc.pid_alive(row["pid"]):
            wos.update(name[len(prefix):].split(", "))
    return wos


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
