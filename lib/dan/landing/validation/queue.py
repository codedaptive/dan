from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from dan.buildq.launch import buildq_labels
from dan.landing.shared.commands import now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .commands import checked
from .restarts import own_checkout, write_request
from .stages import restart_lock


def save_buildq_restart(ports: LandingPorts, rdir: Path, request: dict) -> None:
    write_request(ports.files, rdir / "buildq.json", request)


def request_buildq_restart(ports: LandingPorts, qdir: Path, tip: str, files: list[str]) -> None:
    with restart_lock(ports, qdir) as rdir:
        save_buildq_restart(ports, rdir, {"requested": now(ports), "requested_ts": ports.clock.now(), "tip": tip,
                                  "files": files})


def buildq_restart_step(ports: LandingPorts, team: Team, qdir: Path | None = None, kickstart: Callable | None = None,
                        agents: Path | None = None) -> bool:
    """Restart the build queue at once if a restart is requested: its runner adopts running jobs, so nothing waits
    (D584). The runners restarted are the installed launchd agents in agents that run this checkout's build queue on
    qdir (buildq_labels); one on another queue is left running. One NOTE to the orchestrator
    says how it went; the request is removed either way."""
    qdir = qdir if qdir is not None else ports.buildq_dir()
    agents = agents if agents is not None else ports.home / "Library" / "LaunchAgents"
    if not ports.files.exists(qdir.parent / "restart" / "buildq.json"):
        return False
    with restart_lock(ports, qdir) as rdir:
        path = rdir / "buildq.json"
        if not ports.files.exists(path):
            return False
        tip = json.loads(ports.files.read_text(path))["tip"][:10]
        try:
            team.notify(
                seat_recipient(team.m, "orc"), "NOTE",
                _kickstart_labels(ports, team, qdir, agents, kickstart, tip),
            )
        finally:
            ports.files.remove(path)
        return True


def _kickstart_labels(ports: LandingPorts, team: Team, qdir: Path, agents: Path, kickstart: Callable | None, tip: str) -> str:
    """Kickstart each build-queue label for qdir and say how it went."""
    labels = buildq_labels(ports.root, qdir, agents, files=ports.files, expand=ports.files.expanduser)
    if not labels:
        return (f"No installed plist in {agents} runs this checkout's build queue for {qdir}; "
                f"restart it by hand for {tip}")
    if kickstart is None and ports.uid is None:
        return (f"launchd is unavailable here, so {', '.join(labels)} was not restarted for "
                f"{team.m.get('base', 'main')} {tip}; restart it by hand")
    for label in labels:
        try:
            if kickstart is None:
                checked(ports.proc, ["launchctl", "kickstart", "-k", f"gui/{ports.uid}/{label}"], capture="inherit")
            else:
                kickstart(label)
        except (OSError, ProcessError) as ex:
            return f"Could not restart {label} at {tip}: {ex}; restart it by hand"
    return f"Restarted {', '.join(labels)} for {team.m.get('base', 'main')} {tip}"


def drive_buildq_restart(ports: LandingPorts, team: Team) -> None:
    if not own_checkout(ports, team):
        return
    try:
        buildq_restart_step(ports, team)
    except Exception as ex:
        ports.diagnostic(f"buildq_restart_step: {type(ex).__name__}: {ex}", flush=True)
