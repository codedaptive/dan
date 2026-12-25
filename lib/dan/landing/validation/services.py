from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from dan.landing.runners.jobs import plist_path
from dan.landing.shared.commands import now
from dan.landing.shared.v54_refused import V54Refused
from dan.model import jobs as runner_labels
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .restarts import write_request


def promote_note(ports: LandingPorts, team: Team, msg: str) -> None:
    """A failure after the base has moved: on stderr (the runner's log) and as a NOTE to team's orchestrator."""
    ports.diagnostic(msg)
    team.notify(team.c("orchestrator", "orc"), "NOTE", msg)


def manifest_team(ports: LandingPorts, team: Team, manifest: Path, tip: str) -> Team | None:
    """Load the team a runner job or loop names. A refused v5.4 manifest is skipped with one
    diagnostic line naming it; an unreadable one gets a promote_note, since the base has already moved."""
    try:
        return ports.team(manifest, create=False)
    except V54Refused as ex:
        ports.diagnostic(f"{manifest} not restarted at {tip[:10]}: {ex.line}")
        return None
    except (OSError, ValueError, KeyError) as ex:
        promote_note(ports, team, f"{manifest} not restarted at {tip[:10]}: its manifest cannot be read: "
                           f"{type(ex).__name__}: {ex}")
        return None


def request_runner_restarts(ports: LandingPorts, team: Team, tip: str, manifests: set[Path] | None = None) -> None:
    """Ask every runner whose launchd program is team.repo's codeteam-land to restart at tip, wherever its manifest
    lives (D544), or with manifests only those whose manifest resolves to one of them; each
    restarts itself between jobs (runner_restart)."""
    request = {"requested": now(ports), "requested_ts": ports.clock.now(), "tip": tip}
    for manifest, command in ports.runner_jobs(team.repo, plist_path(ports, team).parent):
        if manifests is not None and ports.files.resolve(manifest) not in manifests:
            continue
        target = manifest_team(ports, team, manifest, tip)
        if target is None:
            continue
        directory = target.dir / "restart"
        ports.files.ensure_folder(directory)
        path = directory / f"{command}.json"
        # Readers see a whole request even when they finish a job during this write.
        write_request(ports.files, path, request)


def refresh_team_lanes(ports: LandingPorts, team: Team, files: list[str], tip: str) -> None:
    """A changed manifest in this checkout's teams/ refreshes its team's team.json lanes, which the zone guard reads
    (Q-live-walls, D492). The base has moved, so each failure, an import one too, is a NOTE."""
    try:
        messages = ports.refresh_lanes(team.repo, files, sorted(ports.files.glob(ports.root / "teams", "*.toml")),
                                                        ports.root / "bin" / "codeteam")
    except Exception as ex:
        messages = [f"team.json lanes not refreshed at {tip[:10]}: {type(ex).__name__}: {ex}"]
    for msg in messages:
        promote_note(ports, team, msg)


def runner_restart(ports: LandingPorts, team: Team, command: str, job: tuple[float, Callable[[], str]] | None = None) -> bool:
    """At a whole-stage boundary, consume a request and let launchd's KeepAlive load the new program. The line goes to
    the runner's own log (<land>/<command>.log), not to the orchestrator: a routine restart asks nothing of it, and
    the watchdog reports a runner that does not come back (Orc-Mortar #4097, D398: three NOTEs to every team for each
    move of codeteam's main, labelled with the team's base as if its own main had moved)."""
    path = team.dir / "restart" / f"{command}.json"
    if not ports.files.exists(path):
        return False
    request = json.loads(ports.files.read_text(path))
    boundary = (f"it restarted after its job ended: {job[1]()}" if job is not None and job[0] < request["requested_ts"]
                else "it had no job running")
    runner = {"queue-run": "land", "recheck-run": "recheck", "validate-run": "validate"}[command]
    ports.stdout(f"{now(ports)} restarting {runner_labels.PREFIX}.codeteam-{runner}.{team.manifest.stem}: "
          f"codeteam's landing tool changed (codeteam {request['tip'][:10]}); {boundary}", flush=True)
    ports.files.remove(path)
    return True
