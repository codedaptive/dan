from __future__ import annotations

import re
import signal
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .commands import checked
from .services import manifest_team, promote_note


def loop_processes(ports: LandingPorts, program: Path) -> dict[Path, list[int]]:
    """Group codeteam2 run PIDs by resolved manifest path. Only loops whose executable resolves to the supplied
    program count, not sessions, shell parents or loops running another checkout's codeteam2."""
    processes = {}
    pattern = re.compile(r"\s*(\d+)\s+(?:(?:\S*/)?[Pp]ython[\d.]*(?:\s+-\S+)*\s+)?"
                         r"((?:\S*/)?codeteam2)\s+run\s+(.+?)\s*")
    program = ports.files.resolve(program)
    listing = checked(ports.proc, ["ps", "-axo", "pid=,command="])
    for line in record_text(listing.stdout, "strict").splitlines():
        if (match := pattern.fullmatch(line)) and ports.files.resolve(ports.files.expanduser(match[2], strict=True)) == program:
            manifest = ports.files.resolve(ports.files.expanduser(match[3], strict=True))
            processes.setdefault(manifest, []).append(int(match[1]))
    return processes


def wait_loop_exit(ports: LandingPorts, target: Team) -> bool:
    lock_path = (target.root if "worktree_root" in target.m else
                 ports.home / "devlop" / f"{target.m['product']}-team") / "team" / "v2" / "run.lock"
    if not ports.files.exists(lock_path):
        return True
    # Promotion has already moved the base; a stuck loop must not hold up all other restarts.
    deadline = ports.clock.monotonic() + 30
    while True:
        token = ports.files.lock(lock_path, timeout=0, mode=0o666)
        if token is not None:
            ports.files.unlock(token)
            return True
        remaining = deadline - ports.clock.monotonic()
        if remaining <= 0:
            return False
        ports.clock.sleep(min(0.1, remaining))


def restart_loops(ports: LandingPorts, teams: list[Team], tip: str, processes: dict[Path, list[int]], program: Path) -> None:
    """Stop each team's loops in processes and start the team's loop again with program's ensure-loop."""
    for target in teams:
        pids = processes.get(target.manifest, [])
        if not pids:
            continue
        for pid in pids:
            try:
                ports.proc.signal(pid, signal.SIGTERM)
            except ProcessError as error:
                if isinstance(error.__cause__, ProcessLookupError):
                    continue
                if isinstance(error.__cause__, OSError):
                    raise error.__cause__ from None
                raise
        if not wait_loop_exit(ports, target):
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: run.lock still held after 30 s."
            ports.diagnostic(msg)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        try:
            checked(ports.proc, [str(program), "ensure-loop", str(target.manifest)], capture="inherit")
        except (ProcessError, OSError) as ex:
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: ensure-loop failed: {ex}"
            ports.diagnostic(msg)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        target.notify(target.c("orchestrator", "orc"), "NOTE",
                      f"Restarted codeteam2 loop for {target.manifest.stem} at {tip[:10]}; no session ended.")


def restart_repo_loops(ports: LandingPorts, team: Team, tip: str) -> None:
    """Restart every codeteam2 loop that runs team.repo's codeteam2, wherever its manifest lives (D544). A NOTE asks
    for a check by hand when this team's manifest has no loop running the landing install's codeteam2, the program
    team loops are started with. The base has already moved: a failed process listing is a NOTE, never raised past
    the promote."""
    program = team.repo / "v2" / "bin" / "codeteam2"
    live = ports.root / "v2" / "bin" / "codeteam2"
    try:
        running = loop_processes(ports, live)
        shared = ports.files.resolve(program) == ports.files.resolve(live)
        processes = running if shared else loop_processes(ports, program)
    except (ProcessError, OSError) as ex:
        promote_note(ports, team, f"codeteam2 loops not restarted at {tip[:10]}: listing the processes with ps failed: {ex}")
        return
    if ports.files.resolve(team.manifest) not in running:
        promote_note(ports, team, f"codeteam2 loops not restarted at {tip[:10]}: ps listed no codeteam2 run loop of "
                     f"{team.manifest} from {live}; check the loops and restart them by hand")
    teams = [target for target in (manifest_team(ports, team, manifest, tip) for manifest in sorted(processes)) if target]
    restart_loops(ports, teams, tip, processes, program)
