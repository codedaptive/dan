import sys
from pathlib import Path

from dan.landing.review.reports import halted
from dan.landing.runners.jobs import service_jobs, service_plist
from dan.landing.shared.commands import CommandResult, command_text, die
from dan.model import jobs as runner_labels
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_service(ports: LandingPorts, team: Team, a, *, system: str = sys.platform) -> None:
    """Install, remove or report the queue-run and validate-run launchd jobs.

    Install skips a job whose plist already holds the bytes it would write and which launchctl shows loaded: no
    write, no bootout, no bootstrap, no line; when every job is skipped it prints `service install: already done`.
    Any other job is reinstalled. Install polls after each bootout and continues after reported failures, naming them
    and exiting non-zero. A job whose reinstall is refused or whose load fails has a plist this install created
    removed, and one it overwrote given its old bytes back, so no new job is left. Status and remove also find a job
    still under the old label prefix; status takes the com.codeteam job when its plist is installed, else the old job
    when its plist is installed, else whichever is loaded, com.codeteam first; remove finds the old job by its plist's
    Label as install does. All restart on exit and idle while the team is halted; restart requests exit
    between whole jobs.
    """
    if system != "darwin" or ports.uid is None:
        die(ports, "service: launchd jobs run on macOS only", 1)
    uid = ports.uid
    failed = []
    jobs = service_jobs(ports, team)
    skipped = 0
    for label, subcommand, path, log in jobs:
        if a.action == "install":
            if _job_current(ports, team, label, subcommand, path, log, uid):
                skipped += 1
            elif not _install_job(ports, team, label, subcommand, path, log, uid):
                failed.append(label)
        elif a.action == "remove":
            _remove_job(ports, label, path, uid)
        else:
            _job_status(ports, team, label, path, uid)
    if failed:
        die(ports, f"service install: {len(failed)} job(s) not installed: {', '.join(failed)}", 1)
    if a.action == "install" and skipped == len(jobs):
        ports.emit("service install: already done")


def _job_current(ports: LandingPorts, team: Team, label: str, subcommand: str, path: Path, log: Path, uid: int) -> bool:
    """True when path holds exactly the plist install would write and launchd has the job loaded; the bytes are
    compared first, so a missing or changed plist asks launchctl nothing."""
    return (
        ports.files.exists(path)
        and ports.files.read_bytes(path) == service_plist(ports, team, label, subcommand, log).encode()
        and _launchd_print(ports, label, uid).returncode == 0
    )


def _install_job(ports: LandingPorts, team: Team, label: str, subcommand: str, path: Path, log: Path, uid: int) -> bool:
    before = ports.files.read_bytes(path) if ports.files.exists(path) else None
    ports.files.write_text(path, service_plist(ports, team, label, subcommand, log))
    reason = ports.launchd.reinstall(label, path).reason
    if reason:
        if before is None:
            ports.files.remove(path)
        else:
            ports.files.write(path, before)
        ports.emit(f"{label} not installed: {reason}", file=ports.stderr())
        return False
    ports.emit(f"installed {label}: {subcommand} for {team.manifest.stem}, log {log}")
    return True


def _remove_job(ports: LandingPorts, label: str, path: Path, uid: int) -> None:
    ports.proc.run(["launchctl", "bootout", f"gui/{uid}/{label}"], stdin=None)
    ports.files.remove(path, missing_ok=True)
    ports.emit(f"removed {label}")
    old = runner_labels.old_label(label)
    agents = path.parent
    if not ports.launchd.old_job_present(label, agents):
        return
    if ports.launchd.retire_old_label(label, agents):
        ports.emit(f"removed {old}")
    else:
        ports.emit(f"{old} not removed: still loaded", file=ports.stderr())


def _status_label(ports: LandingPorts, label: str, path: Path, uid: int) -> tuple[str, CommandResult]:
    """The label status reports and its launchctl print: the installed plist's job, com.codeteam first
    (SPEC-launchd-labels 2.2); with neither installed, whichever is loaded, com.codeteam first, else com.codeteam."""
    old = runner_labels.old_label(label)
    if ports.files.exists(path):
        return label, _launchd_print(ports, label, uid)
    if ports.launchd.old_job_installed(label, path.parent):
        return old, _launchd_print(ports, old, uid)
    r = _launchd_print(ports, label, uid)
    if r.returncode == 0:
        return label, r
    old_r = _launchd_print(ports, old, uid)
    return (old, old_r) if old_r.returncode == 0 else (label, r)


def _job_status(ports: LandingPorts, team: Team, label: str, path: Path, uid: int) -> None:
    shown, r = _status_label(ports, label, path, uid)
    state = next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("state =")), "not loaded")
    ports.emit(f"{shown}: {state}{' (team halted: idle)' if halted(team, ports=ports) else ''}")


def _launchd_print(ports: LandingPorts, label: str, uid: int) -> CommandResult:
    return command_text(ports, ["launchctl", "print", f"gui/{uid}/{label}"])
