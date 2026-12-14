# cmd_service: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports these too; the lines here let scripts/interface_extract.py, which reads one file at a
# time, see runner_labels.PREFIX, runner_labels.OLD_PREFIX and the launchctl binding this file uses.
from dan.program import services
from dan.model import jobs as runner_labels


def cmd_service(team: Team, a) -> None:
    """Install, remove or report the queue-run, recheck-run and validate-run launchd jobs.

    Install skips a job whose plist already holds the bytes it would write and which launchctl shows loaded: no
    write, no bootout, no bootstrap, no line; when every job is skipped it prints `service install: already done`.
    Any other job is reinstalled. Install polls after each bootout and continues after reported failures, naming them
    and exiting non-zero. A job whose reinstall is refused or whose load fails has a plist this install created
    removed, and one it overwrote given its old bytes back, so no new job is left. Status and remove also find a job
    still under the old label prefix; status takes the com.codeteam job when its plist is installed, else the old job
    when its plist is installed, else whichever is loaded, com.codeteam first; remove finds the old job by its plist's
    Label as install does. All restart on exit and idle while the team is halted; Stage 7 restart requests exit
    between whole stage jobs.
    """
    uid = os.getuid()
    failed = []
    jobs = service_jobs(team)
    skipped = 0
    for label, subcommand, path, log in jobs:
        if a.action == "install":
            if _job_current(team, label, subcommand, path, log, uid):
                skipped += 1
            elif not _install_job(team, label, subcommand, path, log, uid):
                failed.append(label)
        elif a.action == "remove":
            _remove_job(label, path, uid)
        else:
            _job_status(team, label, path, uid)
    if failed:
        die(f"service install: {len(failed)} job(s) not installed: {', '.join(failed)}", 1)
    if a.action == "install" and skipped == len(jobs):
        print("service install: already done")


def _job_current(team: Team, label: str, subcommand: str, path: Path, log: Path, uid: int) -> bool:
    """True when path holds exactly the plist install would write and launchd has the job loaded; the bytes are
    compared first, so a missing or changed plist asks launchctl nothing."""
    return (path.exists() and path.read_bytes() == service_plist(team, label, subcommand, log).encode()
            and _launchd_print(label, uid).returncode == 0)


def _install_job(team: Team, label: str, subcommand: str, path: Path, log: Path, uid: int) -> bool:
    before = path.read_bytes() if path.exists() else None
    path.write_text(service_plist(team, label, subcommand, log))
    reason = services.launchctl(uid).reinstall(label, path).reason
    if reason:
        if before is None:
            path.unlink()
        else:
            path.write_bytes(before)
        print(f"{label} not installed: {reason}", file=sys.stderr)
        return False
    print(f"installed {label}: {subcommand} for {team.manifest.stem}, log {log}")
    return True


def _remove_job(label: str, path: Path, uid: int) -> None:
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
    path.unlink(missing_ok=True)
    print(f"removed {label}")
    old = runner_labels.old_label(label)
    agents = path.parent
    if not services.launchctl(uid).old_job_present(label, agents):
        return
    if services.launchctl(uid).retire_old_label(label, agents):
        print(f"removed {old}")
    else:
        print(f"{old} not removed: still loaded", file=sys.stderr)


def _status_label(label: str, path: Path, uid: int) -> tuple[str, subprocess.CompletedProcess]:
    """The label status reports and its launchctl print: the installed plist's job, com.codeteam first
    (SPEC-launchd-labels 2.2); with neither installed, whichever is loaded, com.codeteam first, else com.codeteam."""
    old = runner_labels.old_label(label)
    if path.exists():
        return label, _launchd_print(label, uid)
    if services.launchctl(uid).old_job_installed(label, path.parent):
        return old, _launchd_print(old, uid)
    r = _launchd_print(label, uid)
    if r.returncode == 0:
        return label, r
    old_r = _launchd_print(old, uid)
    return (old, old_r) if old_r.returncode == 0 else (label, r)


def _job_status(team: Team, label: str, path: Path, uid: int) -> None:
    shown, r = _status_label(label, path, uid)
    state = next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("state =")), "not loaded")
    print(f"{shown}: {state}{' (team halted: idle)' if halted(team) else ''}")


def _launchd_print(label: str, uid: int) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", "print", f"gui/{uid}/{label}"], capture_output=True, text=True)
